"""
Huey-Tasks für das Backup-System. Läuft im 'worker'-Service
(python manage.py run_huey), nicht im App-Prozess. Wird von `manage.py
run_huey` automatisch entdeckt (autodiscover_modules("tasks")), keine
manuelle Registrierung nötig.
"""
import os
from pathlib import Path

from huey import crontab
from huey.contrib.djhuey import db_periodic_task, db_task

from .services import create_backup, restore_backup


def _backup_crontab():
    expr = os.getenv("BACKUP_CRON", "0 3 * * *")
    minute, hour, day, month, day_of_week = expr.split()
    return crontab(minute=minute, hour=hour, day=day, month=month, day_of_week=day_of_week)


@db_periodic_task(_backup_crontab())
def nightly_backup_task():
    create_backup(note="automatisch (Huey-Zeitplan)")


@db_task()
def restore_backup_task(filename: str = None, staged_path: str = None):
    """
    Führt restore_backup() im Worker-Prozess aus, damit der Admin-Request
    (Gunicorn) nicht durch den potenziell langen loaddata-Lauf in den
    Worker-Timeout läuft (siehe Restore-Vorfall Juli 2026). `staged_path`
    zeigt auf eine hochgeladene Datei im gemeinsamen Backup-Volume (app +
    worker teilen sich `backup_data`, siehe docker-compose.yml) und wird
    nach der Verarbeitung immer gelöscht, unabhängig vom Ergebnis.
    """
    try:
        if staged_path:
            restore_backup(local_path=Path(staged_path))
        else:
            restore_backup(filename=filename)
    finally:
        if staged_path:
            Path(staged_path).unlink(missing_ok=True)
