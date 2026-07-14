from django.core.management.base import BaseCommand

from backup_manager.services import rotate_backups


class Command(BaseCommand):
    help = "Löscht alte Backups gemäß RETENTION_COUNT / RETENTION_DAYS."

    def handle(self, *args, **options):
        rotate_backups()
        self.stdout.write(self.style.SUCCESS("Rotation abgeschlossen."))
