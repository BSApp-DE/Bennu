"""Huey-Tasks für Nachrichten-Benachrichtigungen (Issue #100).

Die eigentliche Business-Logik steckt in reinen Python-Funktionen
(`_send_immediate_notification`, `_send_digest_fuer_intervall`) — testbar ohne
Huey/Redis, analog zur `_calc_und_speichere_punkte`-Konvention. Die
`@task()`/`@db_periodic_task()`-dekorierten Varianten sind dünne Wrapper, die
von der API (Sofort-Fall) bzw. vom Huey-Scheduler (Digest-Fälle) aufgerufen
werden. Läuft im 'worker'-Service (python manage.py run_huey), Sofort-Aufruf
kommt aus dem 'app'-Service (siehe Issue #92 zur App/Worker-Aufteilung).
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.utils import timezone
from huey import crontab
from huey.contrib.djhuey import db_periodic_task, task

from .models import Benachrichtigungseinstellung, Nachricht

User = get_user_model()


def _nachricht_link() -> str:
    return f'{settings.FRONTEND_URL}/nachrichten'


def _send_immediate_notification(nachricht_id: int) -> None:
    """Sendet eine Sofort-Benachrichtigung, falls der Empfänger explizit `intervall=SOFORT`
    eingestellt hat (Default ist TAEGLICH, um den Mailserver nicht zu überlasten). Die Mail
    enthält bewusst keinen Nachrichtentext, nur Hinweis + Link."""
    try:
        n = Nachricht.objects.select_related('empfaenger').get(id=nachricht_id)
    except Nachricht.DoesNotExist:
        return
    if n.empfaenger is None or not n.empfaenger.email:
        return

    einstellung = Benachrichtigungseinstellung.objects.filter(user=n.empfaenger).first()
    intervall = einstellung.intervall if einstellung else Benachrichtigungseinstellung.Intervall.TAEGLICH
    if intervall != Benachrichtigungseinstellung.Intervall.SOFORT:
        return

    send_mail(
        subject='Neue Nachricht in BSApp-Liga',
        message=(
            f'Hallo {n.empfaenger.username},\n\n'
            f'du hast eine neue Nachricht erhalten. Bitte logge dich ein, um sie zu lesen:\n\n'
            f'{_nachricht_link()}'
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[n.empfaenger.email],
        fail_silently=False,
    )


def _send_digest_fuer_intervall(intervall: str) -> int:
    """Sammelt für alle User mit dem gegebenen Intervall die seit `letzte_benachrichtigung_am`
    ungelesenen Nachrichten und verschickt je Empfänger eine gebündelte Sammel-Mail (nur Hinweis
    + Link, kein Klartext). Gibt die Anzahl versendeter Mails zurück (für Tests)."""
    versendet = 0
    einstellungen = Benachrichtigungseinstellung.objects.filter(intervall=intervall).select_related('user')
    for einstellung in einstellungen:
        user = einstellung.user
        if not user.email:
            continue
        seit = einstellung.letzte_benachrichtigung_am
        qs = Nachricht.objects.filter(empfaenger=user, gelesen_am__isnull=True)
        if seit is not None:
            qs = qs.filter(erstellt_am__gt=seit)
        anzahl = qs.count()
        if anzahl == 0:
            einstellung.letzte_benachrichtigung_am = timezone.now()
            einstellung.save(update_fields=['letzte_benachrichtigung_am'])
            continue
        send_mail(
            subject='Neue Nachrichten in BSApp-Liga',
            message=(
                f'Hallo {user.username},\n\n'
                f'du hast {anzahl} neue Nachricht(en) erhalten. Bitte logge dich ein, um sie zu lesen:\n\n'
                f'{_nachricht_link()}'
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        einstellung.letzte_benachrichtigung_am = timezone.now()
        einstellung.save(update_fields=['letzte_benachrichtigung_am'])
        versendet += 1
    return versendet


send_immediate_notification_task = task()(_send_immediate_notification)


@db_periodic_task(crontab(minute=0))
def send_hourly_digest_task():
    _send_digest_fuer_intervall(Benachrichtigungseinstellung.Intervall.STUENDLICH)


@db_periodic_task(crontab(hour=7, minute=0))
def send_daily_digest_task():
    _send_digest_fuer_intervall(Benachrichtigungseinstellung.Intervall.TAEGLICH)


@db_periodic_task(crontab(day_of_week=1, hour=7, minute=0))
def send_weekly_digest_task():
    _send_digest_fuer_intervall(Benachrichtigungseinstellung.Intervall.WOECHENTLICH)
