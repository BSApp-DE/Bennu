from django.core.management.base import BaseCommand

from backup_manager.services import create_backup


class Command(BaseCommand):
    help = "Erstellt ein Backup und lädt es in das konfigurierte Storage-Backend hoch."

    def add_arguments(self, parser):
        parser.add_argument("--note", default="", help="Optionale Notiz zum Backup")

    def handle(self, *args, **options):
        record = create_backup(note=options["note"])
        self.stdout.write(self.style.SUCCESS(f"Backup erstellt: {record.filename} ({record.size_mb} MB)"))
