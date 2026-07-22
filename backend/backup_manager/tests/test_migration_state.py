"""Tests für migrationsstand-bewussten Restore (Issue #151).

Nutzt TransactionTestCase statt TestCase: die Tests rufen selbst echte
migrate()/flush()-Management-Commands auf (DDL), was innerhalb der
savepoint-basierten Transaktionskapselung von TestCase nicht zuverlässig
funktioniert.
"""
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase, override_settings

from backup_manager.services import create_backup, restore_backup
from vereinsverwaltung.models import Region, Verein
from wettkampf.models import Disziplin, Liga


class MigrationStateRestoreTestCase(TransactionTestCase):

    def setUp(self):
        self.tmp_backup_dir = tempfile.mkdtemp()
        self.tmp_media_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp_backup_dir, ignore_errors=True)
        self.addCleanup(shutil.rmtree, self.tmp_media_dir, ignore_errors=True)

        self.backup_manager_settings = {
            'STORAGE_BACKEND': 'local',
            'LOCAL_DIR': self.tmp_backup_dir,
            'DB_DUMP_METHOD': 'dumpdata',
            'INCLUDE_MEDIA': False,
            'DUMPDATA_EXCLUDE': [
                'contenttypes', 'auth.permission', 'admin.logentry',
                'sessions.session', 'backup_manager',
            ],
            'RETENTION_COUNT': 10,
            'RETENTION_DAYS': None,
        }
        override = override_settings(BACKUP_MANAGER=self.backup_manager_settings, MEDIA_ROOT=self.tmp_media_dir)
        override.enable()
        self.addCleanup(override.disable)
        # Sicherheitsnetz: unabhängig davon, wo ein Test unterwegs abbricht,
        # muss die Test-DB am Ende wieder auf vollem Migrationsstand stehen,
        # sonst reißt es nachfolgende Tests in der Suite.
        self.addCleanup(lambda: call_command('migrate', verbosity=0))

    def _build_old_backup_archive(self, record, removed_wettkampf_migrations):
        """Baut aus einem frischen Backup eine Kopie, deren manifest.json
        einen älteren wettkampf-Migrationsstand vorgibt (simuliert ein
        Backup, das vor den entfernten Migrationen erstellt wurde)."""
        archive_path = Path(self.tmp_backup_dir) / record.filename
        with tempfile.TemporaryDirectory() as tmp:
            extract_dir = Path(tmp) / 'content'
            with zipfile.ZipFile(archive_path) as zf:
                zf.extractall(extract_dir)

            manifest_path = extract_dir / 'manifest.json'
            manifest = json.loads(manifest_path.read_text())
            manifest['migrations'] = [
                [app, name] for app, name in manifest['migrations']
                if not (app == 'wettkampf' and name in removed_wettkampf_migrations)
            ]
            manifest_path.write_text(json.dumps(manifest))

            old_archive = Path(self.tmp_backup_dir) / 'old_backup.zip'
            with zipfile.ZipFile(old_archive, 'w', zipfile.ZIP_DEFLATED) as zf:
                for file in extract_dir.rglob('*'):
                    if file.is_file():
                        zf.write(file, file.relative_to(extract_dir))
        return 'old_backup.zip'

    def test_restore_old_backup_replays_migrations_and_keeps_data(self):
        region = Region.objects.create(region_name='Testregion', region_kuerzel='TR', region_typ='Verband')
        disziplin = Disziplin.objects.create(name='Recurve')
        Liga.objects.create(name='Testliga-Alt', region=region, disziplin=disziplin)
        Verein.objects.create(name='Verein Alt', region=region, identifier='valt')

        record = create_backup(note='alter Migrationsstand simuliert')
        old_filename = self._build_old_backup_archive(
            record,
            removed_wettkampf_migrations={
                '0020_druckvorlage',
                '0021_alter_druckvorlage_owner',
                '0022_veranstaltungdruckvorlage',
            },
        )

        restore_backup(filename=old_filename)

        # Daten überlebt...
        self.assertTrue(Liga.objects.filter(name='Testliga-Alt').exists())
        self.assertTrue(Verein.objects.filter(name='Verein Alt').exists())

        # ...und Schema ist wieder auf aktuellem Stand (Tabelle, die erst
        # durch die "entfernten" Migrationen entsteht, wurde beim
        # Vorwärtsmigrieren neu angelegt).
        with connection.cursor() as cursor:
            tables = connection.introspection.table_names(cursor)
        self.assertIn('wettkampf_druckvorlage', tables)

    def test_restore_rejects_squashed_or_deleted_migration(self):
        record = create_backup(note='verweist auf nicht mehr existierende Migration')
        archive_path = Path(self.tmp_backup_dir) / record.filename
        with tempfile.TemporaryDirectory() as tmp:
            extract_dir = Path(tmp) / 'content'
            with zipfile.ZipFile(archive_path) as zf:
                zf.extractall(extract_dir)

            manifest_path = extract_dir / 'manifest.json'
            manifest = json.loads(manifest_path.read_text())
            manifest['migrations'] = [
                [app, name] for app, name in manifest['migrations'] if app != 'wettkampf'
            ]
            manifest['migrations'].append(['wettkampf', '9999_existiert_nicht'])
            manifest_path.write_text(json.dumps(manifest))

            broken_archive = Path(self.tmp_backup_dir) / 'broken_migration_backup.zip'
            with zipfile.ZipFile(broken_archive, 'w', zipfile.ZIP_DEFLATED) as zf:
                for file in extract_dir.rglob('*'):
                    if file.is_file():
                        zf.write(file, file.relative_to(extract_dir))

        with self.assertRaises(Exception):
            restore_backup(filename='broken_migration_backup.zip')
