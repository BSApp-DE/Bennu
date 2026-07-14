from django.core.management.base import BaseCommand, CommandError

from backup_manager.services import restore_backup


class Command(BaseCommand):
    help = "Stellt ein Backup anhand des Dateinamens (aus dem konfigurierten Storage) wieder her."

    def add_arguments(self, parser):
        parser.add_argument("filename", help="Dateiname des Backups, z.B. backup_20260714_030000.zip")

    def handle(self, *args, **options):
        try:
            restore_backup(filename=options["filename"])
        except Exception as exc:
            raise CommandError(str(exc))
        self.stdout.write(self.style.SUCCESS("Wiederherstellung abgeschlossen."))
