"""Brücke zwischen dem Nachrichtensystem und dem Telegram-Kanal (Issue #213).

``nachrichten`` entscheidet nach Intervall und Einstellungen, *wann* benachrichtigt wird; dieses
Modul stößt den Telegram-Versand an. Es wirft nie (best effort) und transportiert nie Betreff,
Absender oder Inhalt einer Nachricht — nur einen allgemeinen Hinweis mit Link."""
import logging

from .channels.base import get_channels
from .dispatch import emit_event
from .models import EventType, TelegramAccount
from .tasks import fan_out_event_task

logger = logging.getLogger('benachrichtigungen')


def has_telegram_link(user) -> bool:
    """Ist mindestens ein (nicht blockierter) Telegram-Chat mit dem Benutzer verknüpft?"""
    return TelegramAccount.objects.filter(user=user, blocked_at__isnull=True).exists()


def telegram_deliverable(user) -> bool:
    """Telegram ist aktiv (Token) und der Benutzer hat einen erreichbaren verknüpften Chat."""
    return any(c.key == 'TELEGRAM' for c in get_channels()) and has_telegram_link(user)


def send_message_hint(user, *, dedupe_key: str, unread_count: int | None = None) -> bool:
    """Stößt den Telegram-Hinweis auf neue interne Nachrichten an. ``True`` wenn ein Ereignis
    angelegt wurde; Fehler werden ohne Personenbezug geloggt und nie weitergereicht."""
    try:
        event, created = emit_event(
            dedupe_key=dedupe_key, type=EventType.INTERNAL_MESSAGE,
            recipient_user=user, unread_count=unread_count,
        )
        if created:
            fan_out_event_task(event.pk)
        return created
    except Exception:  # noqa: BLE001 — darf Nachrichtenversand/Digest nie scheitern lassen
        logger.exception('Telegram-Hinweis für Benutzer %s konnte nicht erzeugt werden', user.pk)
        return False


def send_login_code(user, code: str, ttl_minutes: int) -> bool:
    """Schickt den Login-Code (Zwei-Faktor) an die verknüpften, nicht blockierten Telegram-Chats
    des Benutzers. ``True`` wenn mindestens ein Chat erreicht wurde; wirft nie — der Aufrufer
    fällt bei ``False`` auf E-Mail zurück. Der Code wird nie geloggt."""
    from .channels import telegram as tg

    if not any(c.key == 'TELEGRAM' for c in get_channels()):
        return False
    sent = False
    for account in TelegramAccount.objects.filter(user=user, blocked_at__isnull=True):
        try:
            tg.send_message(
                account.chat_id,
                f'Dein Anmeldecode: {code}\nEr ist {ttl_minutes} Minuten gültig. '
                'Gib ihn niemandem weiter.',
            )
            sent = True
        except tg.TelegramError as e:
            logger.warning('Login-Code konnte nicht per Telegram gesendet werden: %s', type(e).__name__)
    return sent
