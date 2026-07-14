import shutil
import tempfile
from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings

from backup_manager.models import BackupRecord
from backup_manager.services import create_backup


class BackupManagementCommandsTestCase(TestCase):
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

    def test_backup_create_command(self):
        out = StringIO()
        call_command('backup_create', '--note', 'cli-test', stdout=out)

        self.assertIn('Backup erstellt', out.getvalue())
        self.assertEqual(BackupRecord.objects.filter(note='cli-test').count(), 1)

    def test_backup_list_command_empty(self):
        out = StringIO()
        call_command('backup_list', stdout=out)

        self.assertIn('Keine Backups gefunden', out.getvalue())

    def test_backup_list_command_shows_created_backup(self):
        record = create_backup(note='fuer-list')
        out = StringIO()
        call_command('backup_list', stdout=out)

        self.assertIn(record.filename, out.getvalue())

    def test_backup_rotate_command(self):
        out = StringIO()
        call_command('backup_rotate', stdout=out)

        self.assertIn('Rotation abgeschlossen', out.getvalue())

    def test_backup_restore_command(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        User.objects.create_user(username='cli_restore', password='Testpass123!')
        record = create_backup(note='vor-cli-restore')
        User.objects.filter(username='cli_restore').delete()

        out = StringIO()
        call_command('backup_restore', record.filename, stdout=out)

        self.assertIn('Wiederherstellung abgeschlossen', out.getvalue())
        self.assertTrue(User.objects.filter(username='cli_restore').exists())

    def test_backup_restore_command_unknown_file_raises(self):
        from django.core.management.base import CommandError

        with self.assertRaises(CommandError):
            call_command('backup_restore', 'does-not-exist.zip')
