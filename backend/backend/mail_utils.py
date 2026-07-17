"""Zentraler, ratenbegrenzter E-Mail-Versand (app-übergreifend, ohne Django-App-Bindung).

Für alle nicht-zeitkritischen Mails gedacht (Nachrichten-Benachrichtigungen, Vereins-
Einladungen, ...). MFA-Login-/Resend-Codes laufen bewusst NICHT hierüber — die bleiben
synchron und ungedrosselt (siehe `accounts/api.py:_send_mail_otp`), da ein verzögerter
Login-Code den Nutzer im Anmeldevorgang blockieren würde.

Viele E-Mail-Provider begrenzen die Versandrate (pro Minute oder Stunde) und werten ein
Überschreiten als Spam-Indiz. `MAIL_RATE_LIMIT`/`MAIL_RATE_LIMIT_WINDOW_SECONDS` (ENV,
Default deaktiviert) nutzen Hueys eingebauten Rate-Limiter: Wird das Kontingent im
aktuellen Zeitfenster überschritten, wirft `HUEY.rate_limit(...).acquire()` intern
`RateLimitExceeded` — Hueys Consumer fängt das automatisch ab und plant den Task verzögert
neu ein (siehe huey.api.Executor._execute), es geht also keine Mail verloren, nur später
gesendet. Läuft im 'worker'-Service (python manage.py run_huey), nicht im App-Prozess.
"""
import os

from django.conf import settings
from django.core.mail import send_mail
from huey.contrib.djhuey import HUEY, task

_MAIL_RATE_LIMIT = int(os.getenv('MAIL_RATE_LIMIT', '0'))
_MAIL_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv('MAIL_RATE_LIMIT_WINDOW_SECONDS', '60'))


@task()
def send_mail_task(subject: str, message: str, recipient_list: list[str]) -> None:
    if _MAIL_RATE_LIMIT:
        HUEY.rate_limit('mail', _MAIL_RATE_LIMIT, _MAIL_RATE_LIMIT_WINDOW_SECONDS).acquire()
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=recipient_list,
        fail_silently=False,
    )


def send_mail_rate_limited(subject: str, message: str, recipient_list: list[str]) -> None:
    """Öffentliche Einstiegsstelle — enqueued als Huey-Task, damit Ratenbegrenzung +
    automatischer Retry zentral an einer Stelle greifen, unabhängig davon, ob der Aufrufer
    selbst bereits ein Huey-Task ist (z.B. `nachrichten/tasks.py`) oder ein normaler
    Request-Handler (z.B. `vereinsverwaltung/api.py:einladen`)."""
    send_mail_task(subject, message, recipient_list)
