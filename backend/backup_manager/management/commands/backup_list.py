from django.core.management.base import BaseCommand

from backup_manager.storage import get_storage_backend


class Command(BaseCommand):
    help = "Listet alle im konfigurierten Storage-Backend vorhandenen Backup-Dateien auf."

    def handle(self, *args, **options):
        backend = get_storage_backend()
        filenames = backend.list()
        if not filenames:
            self.stdout.write("Keine Backups gefunden.")
            return
        for filename in filenames:
            self.stdout.write(filename)
