from django.apps import AppConfig


class BackupManagerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "backup_manager"
    verbose_name = "Backup Manager"

    def ready(self):
        # Registriert die eingebauten Backup-Quellen (Datenbank + Media),
        # sobald die App-Registry vollständig geladen ist.
        # Andere Apps registrieren ihre eigenen Quellen genauso in ihrer
        # eigenen AppConfig.ready() - siehe example_integration.py
        from . import builtin_sources  # noqa: F401
