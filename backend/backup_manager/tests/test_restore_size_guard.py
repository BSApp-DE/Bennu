"""Regressionstests: Zip-Bomben-Schutz beim Restore und /media/-Härtung
gegen relatives BACKUP_DIR (Issue #97, Punkte 2 + 3)."""
import shutil
import tempfile
from pathlib import Path

from django.test import Client, TestCase, override_settings

from backup_manager.services import create_backup, restore_backup


class RestoreSizeGuardTestCase(TestCase):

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
        override = override_settings(BACKUP_MANAGER=self.backup_manager_settings, MEDIA_ROOT=self.tmp_media_dir)
        override.enable()
        self.addCleanup(override.disable)

    def test_restore_rejects_archive_exceeding_uncompressed_limit(self):
        record = create_backup(note='fuer-groessen-check')

        with override_settings(
                BACKUP_MANAGER={**self.backup_manager_settings, 'MAX_RESTORE_UNCOMPRESSED_MB': 0}
        ):
            with self.assertRaises(ValueError):
                restore_backup(filename=record.filename)

    def test_restore_succeeds_within_default_limit(self):
        record = create_backup(note='normal-gross')
        # Löst keine Exception aus -> Default-Limit (10 GB) lässt normale Backups durch
        restore_backup(filename=record.filename)


class MediaRouteGuardTestCase(TestCase):
    """Ein relativer LOCAL_DIR resolved unter MEDIA_ROOT (gewolltes, getestetes
    Verhalten von LocalStorageBackend) — die /media/-Route muss diesen Pfad
    trotzdem konsequent blockieren, da er sonst ohne Auth abrufbar wäre.

    Wichtig: das 'document_root' der /media/-URL wird beim Import von
    backend/urls.py einmalig aus settings.MEDIA_ROOT gelesen — override_settings
    (MEDIA_ROOT=...) wirkt sich darauf NICHT mehr aus. Die Testdateien müssen
    daher unter dem tatsächlichen (echten) MEDIA_ROOT liegen, nicht in einem
    Tempdir; LOCAL_DIR bleibt dynamisch (wird pro Request neu gelesen).
    """

    def setUp(self):
        from django.conf import settings as django_settings

        self.real_media_root = Path(django_settings.MEDIA_ROOT)
        self.guard_test_subdir = f'_guard_test_backups_{id(self)}'
        override = override_settings(
            BACKUP_MANAGER={'STORAGE_BACKEND': 'local', 'LOCAL_DIR': self.guard_test_subdir},
        )
        override.enable()
        self.addCleanup(override.disable)

        backups_dir = self.real_media_root / self.guard_test_subdir
        backups_dir.mkdir(parents=True, exist_ok=True)
        (backups_dir / 'backup_20260101_000000_000000.zip').write_bytes(b'not-a-real-zip-just-test-bytes')
        self.addCleanup(shutil.rmtree, backups_dir, ignore_errors=True)

        other_dir = self.real_media_root / '_guard_test_other'
        other_dir.mkdir(parents=True, exist_ok=True)
        (other_dir / 'verein.png').write_bytes(b'\x89PNG\r\n\x1a\n')
        self.addCleanup(shutil.rmtree, other_dir, ignore_errors=True)

        self.client = Client()

    def test_backup_file_under_relative_local_dir_not_served(self):
        r = self.client.get(f'/media/{self.guard_test_subdir}/backup_20260101_000000_000000.zip')
        self.assertEqual(r.status_code, 404)

    def test_other_media_files_still_served(self):
        r = self.client.get('/media/_guard_test_other/verein.png')
        self.assertEqual(r.status_code, 200)
