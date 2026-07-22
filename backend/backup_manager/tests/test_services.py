import json
import shutil
import tempfile
import zipfile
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

    def test_restore_replaces_data_instead_of_merging(self):
        # Issue #145: Restore auf eine bereits befüllte ("andere") Instanz darf
        # nicht mit vorhandenen Primary Keys kollidieren, sondern muss die
        # Zieldaten vollständig ersetzen - genau das verspricht das
        # Admin-Restore-Formular ("bestehende Daten werden überschrieben").
        User.objects.create_user(username='im_backup', password='Testpass123!')
        record = create_backup(note='vor fremden daten')

        # Simuliert eine bereits befüllte Zielinstanz mit eigenen, nicht im
        # Backup enthaltenen Daten - genau das Szenario aus dem Ticket.
        User.objects.filter(username='im_backup').delete()
        User.objects.create_user(username='nur_auf_zielinstanz', password='Testpass123!')

        restore_backup(filename=record.filename)

        self.assertTrue(User.objects.filter(username='im_backup').exists())
        self.assertFalse(User.objects.filter(username='nur_auf_zielinstanz').exists())

    def test_create_backup_excludes_backup_manager_metadata(self):
        # backup_manager ist instanz-lokal (beschreibt, welche Backups AUF
        # DIESER Instanz im Storage liegen) und darf nie Teil des portablen
        # Datenbestands werden - sonst zeigt eine andere Instanz nach dem
        # Restore Backup-Einträge an, deren ZIP-Dateien dort gar nicht
        # existieren.
        settings_with_default_exclude = {
            **self.backup_manager_settings,
            'DUMPDATA_EXCLUDE': self.backup_manager_settings['DUMPDATA_EXCLUDE'] + ['backup_manager'],
        }
        with override_settings(BACKUP_MANAGER=settings_with_default_exclude):
            create_backup(note='erste')
            record2 = create_backup(note='zweite')

            archive_path = Path(self.tmp_backup_dir) / record2.filename
            with zipfile.ZipFile(archive_path) as zf:
                dumped = json.loads(zf.read('database/db.json'))

        models = {obj['model'] for obj in dumped}
        self.assertFalse(any(m.startswith('backup_manager') for m in models))

    def test_failed_restore_rolls_back_and_keeps_target_data(self):
        # Schlägt loaddata mittendrin fehl (hier: Schema-/Datenkonflikt durch
        # doppelten Unique-Wert), darf die Zielinstanz nicht leer stehen
        # bleiben (flush() lief ja schon) - der komplette Restore muss
        # zurückrollen und den Vor-Restore-Zustand der Zielinstanz behalten.
        User.objects.create_user(username='bereits_auf_zielinstanz', password='Testpass123!')

        # AppSetting hat weder natural_key (anders als auth.User/Group, wo
        # loaddata doppelte Werte per Natural-Key-Lookup einfach zusammenführt)
        # noch FK-Abhängigkeiten - zwei Objekte mit demselben unique 'key'
        # verletzen daher zuverlässig den Unique-Constraint beim zweiten Insert.
        broken_dump = [
            {'model': 'einstellungen.appsetting', 'pk': 1,
             'fields': {'key': 'kollidiert', 'value': 'a', 'is_secret': False}},
            {'model': 'einstellungen.appsetting', 'pk': 2,
             'fields': {'key': 'kollidiert', 'value': 'b', 'is_secret': False}},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            content_dir = Path(tmp) / 'content'
            (content_dir / 'database').mkdir(parents=True)
            (content_dir / 'database' / 'db.json').write_text(json.dumps(broken_dump))
            (content_dir / 'manifest.json').write_text(
                json.dumps({'created_at': timezone.now().isoformat(), 'sources': ['database']})
            )
            broken_archive = Path(self.tmp_backup_dir) / 'broken_backup.zip'
            with zipfile.ZipFile(broken_archive, 'w', zipfile.ZIP_DEFLATED) as zf:
                for file in content_dir.rglob('*'):
                    if file.is_file():
                        zf.write(file, file.relative_to(content_dir))

        with self.assertRaises(Exception):
            restore_backup(filename='broken_backup.zip')

        self.assertTrue(User.objects.filter(username='bereits_auf_zielinstanz').exists())

    def test_restore_ignores_backup_manager_entries_from_legacy_archive(self):
        # Belt-and-suspenders: selbst ein Backup, das vor dieser Änderung
        # erstellt wurde und noch backup_manager.backuprecord-Objekte enthält,
        # darf diese beim Restore nicht wieder einspielen.
        User.objects.create_user(username='aus_legacy_backup', password='Testpass123!')
        legacy_record = create_backup(note='legacy')

        archive_path = Path(self.tmp_backup_dir) / legacy_record.filename
        with tempfile.TemporaryDirectory() as tmp:
            extract_dir = Path(tmp) / 'content'
            with zipfile.ZipFile(archive_path) as zf:
                zf.extractall(extract_dir)

            db_json_path = extract_dir / 'database' / 'db.json'
            dumped = json.loads(db_json_path.read_text())
            dumped.append({
                'model': 'backup_manager.backuprecord',
                'fields': {
                    'filename': 'nicht_vorhandenes_backup.zip',
                    'size_bytes': 123,
                    'location': 'local',
                    'sources': ['database'],
                    'note': 'existiert nur auf der Quellinstanz',
                    'created_at': timezone.now().isoformat(),
                },
            })
            db_json_path.write_text(json.dumps(dumped))

            legacy_archive_path = Path(self.tmp_backup_dir) / 'legacy_with_backuprecord.zip'
            with zipfile.ZipFile(legacy_archive_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                for file in extract_dir.rglob('*'):
                    if file.is_file():
                        zf.write(file, file.relative_to(extract_dir))

        restore_backup(filename='legacy_with_backuprecord.zip')

        self.assertTrue(User.objects.filter(username='aus_legacy_backup').exists())
        self.assertFalse(
            BackupRecord.objects.filter(filename='nicht_vorhandenes_backup.zip').exists()
        )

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
