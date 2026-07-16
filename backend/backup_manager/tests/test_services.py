import shutil
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from backup_manager.conf import get_setting
from backup_manager.models import BackupRecord
from backup_manager.registry import BackupRegistry, registry
from backup_manager.services import create_backup, restore_backup, rotate_backups
from backup_manager.storage import LocalStorageBackend

User = get_user_model()


class BackupServiceTestCase(TestCase):
    def setUp(self):
        self.tmp_backup_dir = tempfile.mkdtemp()
        self.tmp_media_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp_backup_dir, ignore_errors=True)
        self.addCleanup(shutil.rmtree, self.tmp_media_dir, ignore_errors=True)

        self.backup_manager_settings = {
            'STORAGE_BACKEND': 'local',
            'LOCAL_DIR': self.tmp_backup_dir,
            'DB_DUMP_METHOD': 'dumpdata',
            'INCLUDE_MEDIA': True,
            'DUMPDATA_EXCLUDE': ['contenttypes', 'auth.permission', 'admin.logentry', 'sessions.session'],
            'RETENTION_COUNT': 10,
            'RETENTION_DAYS': None,
        }
        override = override_settings(
            BACKUP_MANAGER=self.backup_manager_settings,
            MEDIA_ROOT=self.tmp_media_dir,
        )
        override.enable()
        self.addCleanup(override.disable)

    def test_create_backup_creates_record_and_file(self):
        record = create_backup(note='test')

        self.assertTrue(record.filename.startswith('backup_'))
        self.assertTrue(record.filename.endswith('.zip'))
        self.assertGreater(record.size_bytes, 0)
        self.assertEqual(record.location, 'local')
        self.assertIn('database', record.sources)
        self.assertTrue((Path(self.tmp_backup_dir) / record.filename).exists())

    def test_restore_backup_recovers_deleted_user(self):
        User.objects.create_user(username='wird_gesichert', password='Testpass123!')
        record = create_backup(note='vor loeschung')
        User.objects.filter(username='wird_gesichert').delete()
        self.assertFalse(User.objects.filter(username='wird_gesichert').exists())

        restore_backup(filename=record.filename)

        self.assertTrue(User.objects.filter(username='wird_gesichert').exists())

    def test_restore_backup_from_uploaded_file(self):
        User.objects.create_user(username='upload_restore', password='Testpass123!')
        record = create_backup(note='upload-test')
        archive_path = Path(self.tmp_backup_dir) / record.filename
        User.objects.filter(username='upload_restore').delete()

        uploaded = SimpleUploadedFile(record.filename, archive_path.read_bytes())
        restore_backup(uploaded_file=uploaded)

        self.assertTrue(User.objects.filter(username='upload_restore').exists())

    def test_restore_backup_requires_filename_or_upload(self):
        with self.assertRaises(ValueError):
            restore_backup()

    def test_rotate_backups_retention_count(self):
        with override_settings(BACKUP_MANAGER={**self.backup_manager_settings, 'RETENTION_COUNT': 2}):
            r1 = create_backup(note='1')
            create_backup(note='2')
            create_backup(note='3')  # create_backup() ruft rotate_backups() automatisch auf

        remaining = list(BackupRecord.objects.values_list('filename', flat=True))
        self.assertEqual(len(remaining), 2)
        self.assertNotIn(r1.filename, remaining)
        self.assertFalse((Path(self.tmp_backup_dir) / r1.filename).exists())

    def test_rotate_backups_retention_days(self):
        record = create_backup(note='alt')
        BackupRecord.objects.filter(pk=record.pk).update(
            created_at=timezone.now() - timezone.timedelta(days=100)
        )

        with override_settings(
                BACKUP_MANAGER={**self.backup_manager_settings, 'RETENTION_DAYS': 30, 'RETENTION_COUNT': None}
        ):
            rotate_backups()

        self.assertFalse(BackupRecord.objects.filter(pk=record.pk).exists())
        self.assertFalse((Path(self.tmp_backup_dir) / record.filename).exists())

    def test_rotate_backups_keeps_recent_within_retention_days(self):
        record = create_backup(note='frisch')

        with override_settings(
                BACKUP_MANAGER={**self.backup_manager_settings, 'RETENTION_DAYS': 30, 'RETENTION_COUNT': None}
        ):
            rotate_backups()

        self.assertTrue(BackupRecord.objects.filter(pk=record.pk).exists())


class RegistryTestCase(TestCase):
    def test_duplicate_registration_raises(self):
        reg = BackupRegistry()
        reg.register('x', dump=lambda d: None, restore=lambda d: None)
        with self.assertRaises(ValueError):
            reg.register('x', dump=lambda d: None, restore=lambda d: None)

    def test_required_default_true(self):
        reg = BackupRegistry()
        reg.register('x', dump=lambda d: None, restore=lambda d: None)
        self.assertTrue(reg.all()[0].required)

    def test_builtin_sources_are_registered_globally(self):
        # apps.py registriert die eingebauten Quellen einmalig beim App-Start.
        names = {source.name for source in registry.all()}
        self.assertIn('database', names)


class LocalStorageBackendTestCase(TestCase):
    def test_upload_download_list_delete(self):
        tmp_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp_dir, ignore_errors=True)

        with override_settings(BACKUP_MANAGER={'STORAGE_BACKEND': 'local', 'LOCAL_DIR': tmp_dir}):
            backend = LocalStorageBackend()
            src = Path(tmp_dir) / '_src.zip'
            src.write_bytes(b'hello')
            backend.upload(src, 'test.zip')
            self.assertIn('test.zip', backend.list())

            dest = Path(tmp_dir) / '_dest.zip'
            backend.download('test.zip', dest)
            self.assertEqual(dest.read_bytes(), b'hello')

            backend.delete('test.zip')
            self.assertNotIn('test.zip', backend.list())

    def test_relative_local_dir_resolves_under_media_root(self):
        tmp_media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp_media, ignore_errors=True)

        with override_settings(
                BACKUP_MANAGER={'STORAGE_BACKEND': 'local', 'LOCAL_DIR': 'relative-backups'},
                MEDIA_ROOT=tmp_media,
        ):
            backend = LocalStorageBackend()
            self.assertEqual(backend.base_dir, Path(tmp_media) / 'relative-backups')


class ConfTestCase(TestCase):
    def test_get_setting_falls_back_to_default(self):
        with override_settings(BACKUP_MANAGER={}):
            self.assertEqual(get_setting('RETENTION_COUNT'), 10)

    def test_get_setting_uses_override(self):
        with override_settings(BACKUP_MANAGER={'RETENTION_COUNT': 5}):
            self.assertEqual(get_setting('RETENTION_COUNT'), 5)

    def test_get_setting_unknown_key_returns_default_arg(self):
        with override_settings(BACKUP_MANAGER={}):
            self.assertIsNone(get_setting('NICHT_VORHANDEN'))
            self.assertEqual(get_setting('NICHT_VORHANDEN', 'fallback'), 'fallback')
