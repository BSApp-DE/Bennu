"""Huey-Tasks für Nachrichten-Benachrichtigungen (Issue #100).

Die eigentliche Business-Logik steckt in reinen Python-Funktionen
(`_send_immediate_notification`, `_send_digest_fuer_intervall`) — testbar ohne
Huey/Redis, analog zur `_calc_und_speichere_punkte`-Konvention. Die
`@task()`/`@db_periodic_task()`-dekorierten Varianten sind dünne Wrapper, die
von der API (Sofort-Fall) bzw. vom Huey-Scheduler (Digest-Fälle) aufgerufen
werden. Läuft im 'worker'-Service (python manage.py run_huey), Sofort-Aufruf
kommt aus dem 'app'-Service (siehe Issue #92 zur App/Worker-Aufteilung).
"""
from django.contrib.auth import get_user_model
from django.utils import timezone
from huey import crontab
from huey.contrib.djhuey import db_periodic_task, task

from backend.mail_utils import send_branded_mail_rate_limited
from benachrichtigungen.delivery import send_message_hint, telegram_deliverable
from .models import Benachrichtigungseinstellung, Nachricht

User = get_user_model()


def _kanaele(einstellung, user) -> tuple[bool, bool]:
    """Liefert ``(mail, telegram)`` für einen Benutzer (Issue #213). Intervall und
    `nur_neue_nachrichten` gelten für jeden gewählten Kanal gleich. Ist Telegram gewählt, aber
    nicht zustellbar (kein verknüpfter/erreichbarer Chat, Kanal aus), springt die Mail als Ersatz
    ein — sonst gingen Hinweise still verloren."""
    mail = einstellung.kanal_mail if einstellung else True
    telegram = bool(einstellung and einstellung.kanal_telegram)
    if telegram and not telegram_deliverable(user):
        telegram, mail = False, True
    return mail, telegram


def _send_immediate_notification(nachricht_id: int) -> None:
    """Sendet eine Sofort-Benachrichtigung, falls der Empfänger explizit `intervall=SOFORT`
    eingestellt hat (Default ist TAEGLICH, um den Mailserver nicht zu überlasten). Gewählte
    Kanäle: Mail und/oder Telegram (Issue #213). Die Benachrichtigung enthält bewusst keinen
    Nachrichtentext, nur Hinweis + Link."""
    try:
        n = Nachricht.objects.select_related('empfaenger').get(id=nachricht_id)
    except Nachricht.DoesNotExist:
        return
    if n.empfaenger is None:
        return

    einstellung = Benachrichtigungseinstellung.objects.filter(user=n.empfaenger).first()
    intervall = einstellung.intervall if einstellung else Benachrichtigungseinstellung.Intervall.TAEGLICH
    if intervall != Benachrichtigungseinstellung.Intervall.SOFORT:
        return

    mail, telegram = _kanaele(einstellung, n.empfaenger)
    if telegram:
        send_message_hint(n.empfaenger, dedupe_key=f'internal_message:{n.id}')
    if mail and n.empfaenger.email:
        send_branded_mail_rate_limited(
            subject='Neue Nachricht in BSApp - Bennu',
            template_name='emails/nachricht_sofort.html',
            context={'username': n.empfaenger.username},
            recipient_list=[n.empfaenger.email],
        )


def _send_digest_fuer_intervall(intervall: str) -> int:
    """Sammelt für alle User mit dem gegebenen Intervall die seit `letzte_benachrichtigung_am`
    ungelesenen Nachrichten und verschickt je Empfänger eine gebündelte Sammel-Benachrichtigung über die gewählten Kanäle (nur Hinweis
    + Link, kein Klartext). Gibt die Anzahl benachrichtigter Benutzer zurück (für Tests)."""
    versendet = 0
    einstellungen = Benachrichtigungseinstellung.objects.filter(intervall=intervall).select_related('user')
    for einstellung in einstellungen:
        user = einstellung.user
        mail, telegram = _kanaele(einstellung, user)
        if not (telegram or (mail and user.email)):
            continue  # keine Zustelladresse
        seit = einstellung.letzte_benachrichtigung_am
        qs = Nachricht.objects.filter(empfaenger=user, gelesen_am__isnull=True)
        # Issue #36: Default (nur_neue_nachrichten=False) meldet bei jedem Lauf ALLE aktuell
        # ungelesenen Nachrichten erneut, bis sie gelesen sind — kein "Vergessen" mehr möglich.
        # Opt-in (nur_neue_nachrichten=True) behält das alte Verhalten: nur seit der letzten
        # Benachrichtigung neu erstellte Nachrichten zählen.
        if einstellung.nur_neue_nachrichten and seit is not None:
            qs = qs.filter(erstellt_am__gt=seit)
        anzahl = qs.count()
        if anzahl == 0:
            einstellung.letzte_benachrichtigung_am = timezone.now()
            einstellung.save(update_fields=['letzte_benachrichtigung_am'])
            continue
        jetzt = timezone.now()
        if telegram:
            send_message_hint(
                user, dedupe_key=f'internal_digest:{user.pk}:{jetzt.isoformat()}', unread_count=anzahl,
            )
        if mail and user.email:
            send_branded_mail_rate_limited(
                subject='Neue Nachrichten in BSApp - Bennu',
                template_name='emails/nachricht_digest.html',
                context={'username': user.username, 'anzahl': anzahl},
                recipient_list=[user.email],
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
