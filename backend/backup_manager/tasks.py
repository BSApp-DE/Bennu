"""
Periodischer Huey-Task für automatische Backups. Der Zeitplan kommt aus der
ENV-Variable BACKUP_CRON (Standard-Cron-Syntax, z.B. "0 3 * * *") und wird in
Hueys eigene crontab()-Argumente übersetzt. Wird von `manage.py run_huey`
automatisch entdeckt (autodiscover_modules("tasks")), keine manuelle
Registrierung nötig.

Läuft im 'worker'-Service (python manage.py run_huey), nicht im App-Prozess.
"""
import os

from huey import crontab
from huey.contrib.djhuey import db_periodic_task

from .services import create_backup


def _backup_crontab():
    expr = os.getenv("BACKUP_CRON", "0 3 * * *")
    minute, hour, day, month, day_of_week = expr.split()
    return crontab(minute=minute, hour=hour, day=day, month=month, day_of_week=day_of_week)


@db_periodic_task(_backup_crontab())
def nightly_backup_task():
    create_backup(note="automatisch (Huey-Zeitplan)")
