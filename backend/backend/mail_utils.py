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

`send_mail_task`/`send_mail_rate_limited` (Plain-Text) bleiben bewusst erhalten, obwohl seit
Issue #131 kein Produktionscode mehr direkt Plain-Text-Strings verschickt (alle vier
Sendestellen nutzen jetzt `send_branded_mail`/`send_branded_mail_rate_limited`, Issue #120) —
`nachrichten/tests/test_mail_rate_limit.py` testet die Ratenbegrenzungs-Mechanik isoliert
über genau diese Funktionen, und Issue #131s eigene Acceptance Criteria erlauben explizit
einen Plain-Text-Fallback "in der Utility". Kein Aufrufer im Produktionscode nutzt sie mehr,
aber sie bleiben die getestete Grundlage für `send_branded_mail_rate_limited` (beide teilen
sich dieselbe Huey-Rate-Limit-Instanz `HUEY.rate_limit('mail', ...)`).
"""
import os
from email.mime.image import MIMEImage
from pathlib import Path

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from huey.contrib.djhuey import HUEY, task

_MAIL_RATE_LIMIT = int(os.getenv('MAIL_RATE_LIMIT', '0'))
_MAIL_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv('MAIL_RATE_LIMIT_WINDOW_SECONDS', '60'))

LOGO_PATH = Path(__file__).parent / 'mail_assets' / 'liga-logo.png'
LOGO_CID = 'logo@bsapp'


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


def send_branded_mail(
    subject: str,
    template_name: str,
    context: dict,
    recipient_list: list[str],
) -> None:
    """Rendert ein HTML-Email aus `template_name` + `context` (BSApp - Bennu-Branding, siehe
    `backend/templates/emails/base.html`), generiert automatisch einen Plain-Text-Fallback
    (`strip_tags`) und bettet das Logo per CID-Attachment ein. Synchroner, direkter Versand —
    für zeitkritische Mails (MFA-OTP) oder als Ziel eines rate-limitierten Huey-Tasks
    (`send_branded_mail_rate_limited`)."""
    context = {'frontend_url': settings.FRONTEND_URL, **context}
    html_content = render_to_string(template_name, context)
    text_content = strip_tags(html_content)

    msg = EmailMultiAlternatives(
        subject=subject,
        body=text_content,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=recipient_list,
    )
    msg.attach_alternative(html_content, 'text/html')

    # Konsolen-Backend (Dev-Default, siehe settings.py) druckt die komplette MIME-Struktur
    # inkl. base64-kodierter Anhänge ins Terminal — bei eingebettetem Logo >600 Zeilen pro
    # Mail, was den eigentlich interessanten Teil (z.B. den TOTP-Code im Plain-Text-Teil)
    # verschüttet. Logo dort weglassen, HTML+Plain-Text-Teil bleiben unverändert lesbar.
    if LOGO_PATH.exists() and settings.EMAIL_BACKEND != 'django.core.mail.backends.console.EmailBackend':
        with open(LOGO_PATH, 'rb') as f:
            logo_data = f.read()
        # Inline-CID-Bild: EmailMessage.attachments enthält seit neueren Django-Versionen
        # unveränderliche EmailAttachment-Objekte (keine dict-artige Item-Zuweisung mehr
        # möglich) — Header müssen daher direkt auf einem MIMEImage gesetzt werden, bevor es
        # attached wird (Django hängt ein übergebenes MIMEBase-Objekt unverändert an).
        logo = MIMEImage(logo_data)
        logo.add_header('Content-ID', f'<{LOGO_CID}>')
        logo.add_header('Content-Disposition', 'inline', filename='liga-logo.png')
        msg.attach(logo)

    msg.send(fail_silently=False)


@task()
def send_branded_mail_task(subject: str, template_name: str, context: dict, recipient_list: list[str]) -> None:
    if _MAIL_RATE_LIMIT:
        HUEY.rate_limit('mail', _MAIL_RATE_LIMIT, _MAIL_RATE_LIMIT_WINDOW_SECONDS).acquire()
    send_branded_mail(subject, template_name, context, recipient_list)


def send_branded_mail_rate_limited(
    subject: str,
    template_name: str,
    context: dict,
    recipient_list: list[str],
) -> None:
    """Rate-limitierte Einstiegsstelle für HTML-Branded-Mails (Issue #120/#131) — analog zu
    `send_mail_rate_limited`, nur mit Template-Rendering statt Plain-Text. Teilt sich dieselbe
    Huey-Rate-Limit-Instanz (`'mail'`) mit `send_mail_task`."""
    send_branded_mail_task(subject, template_name, context, recipient_list)
