import shutil
import tempfile
from pathlib import Path

from django.contrib.admin.sites import AdminSite
from django.test import TestCase, override_settings

from backup_manager.admin import BackupRecordAdmin
from backup_manager.models import BackupRecord
from backup_manager.services import create_backup


class BackupRecordAdminDeleteTestCase(TestCase):
    """
    Django-Admins Standard-Löschung entfernt nur die DB-Zeile. Ohne den
    delete_model()/delete_queryset()-Override in BackupRecordAdmin bliebe die
    zugehörige .zip-Datei im Storage liegen (siehe Issue #92 Rückmeldung).
    """

    def setUp(self):
        self.tmp_backup_dir = tempfile.mkdtemp()
        self.tmp_media_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp_backup_dir, ignore_errors=True)
        self.addCleanup(shutil.rmtree, self.tmp_media_dir, ignore_errors=True)

        override = override_settings(
            BACKUP_MANAGER={
                'STORAGE_BACKEND': 'local',
                'LOCAL_DIR': self.tmp_backup_dir,
                'DB_DUMP_METHOD': 'dumpdata',
                'INCLUDE_MEDIA': True,
                'DUMPDATA_EXCLUDE': ['contenttypes', 'auth.permission', 'admin.logentry', 'sessions.session'],
                'RETENTION_COUNT': 10,
                'RETENTION_DAYS': None,
            },
            MEDIA_ROOT=self.tmp_media_dir,
        )
        override.enable()
        self.addCleanup(override.disable)

        self.admin = BackupRecordAdmin(BackupRecord, admin_site=AdminSite())

    def test_delete_model_removes_file_from_storage(self):
        record = create_backup(note='single-delete')
        archive_path = Path(self.tmp_backup_dir) / record.filename
        self.assertTrue(archive_path.exists())

        self.admin.delete_model(request=None, obj=record)

        self.assertFalse(BackupRecord.objects.filter(pk=record.pk).exists())
        self.assertFalse(archive_path.exists())

    def test_delete_queryset_removes_files_from_storage(self):
        r1 = create_backup(note='bulk-1')
        r2 = create_backup(note='bulk-2')
        path1 = Path(self.tmp_backup_dir) / r1.filename
        path2 = Path(self.tmp_backup_dir) / r2.filename
        self.assertTrue(path1.exists())
        self.assertTrue(path2.exists())

        self.admin.delete_queryset(request=None, queryset=BackupRecord.objects.filter(pk__in=[r1.pk, r2.pk]))

        self.assertEqual(BackupRecord.objects.filter(pk__in=[r1.pk, r2.pk]).count(), 0)
        self.assertFalse(path1.exists())
        self.assertFalse(path2.exists())
