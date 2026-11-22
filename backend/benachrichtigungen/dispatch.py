"""Ereignis-Dispatcher (Issue #209).

``emit_event`` legt ein Ereignis idempotent an (``dedupe_key``); ``dispatch_event`` löst es je
aktivem Kanal in Empfänger auf und legt je Empfänger einen ausstehenden ``DeliveryLog``-Auftrag
an. Die eigentliche Zustellung (Huey-Tasks) folgt in einem späteren Ticket — hier nur Fan-out.
Der bestehende Mail-Weg bleibt unberührt.
"""
from django.db import IntegrityError, transaction

from .channels.base import get_channels
from .models import DeliveryLog, NotificationEvent


def emit_event(*, dedupe_key: str, **fields) -> tuple[NotificationEvent, bool]:
    """Gibt ``(event, created)`` zurück; ein bereits bekannter ``dedupe_key`` erzeugt kein Duplikat."""
    try:
        with transaction.atomic():
            return NotificationEvent.objects.create(dedupe_key=dedupe_key, **fields), True
    except IntegrityError:
        return NotificationEvent.objects.get(dedupe_key=dedupe_key), False


def dispatch_event(event: NotificationEvent) -> list[DeliveryLog]:
    """Legt je Kanal und Empfänger einen ``PENDING``-Auftrag an (idempotent); gibt neue zurück."""
    created: list[DeliveryLog] = []
    for channel in get_channels():
        for recipient in channel.resolve_recipients(event):
            log, is_new = DeliveryLog.objects.get_or_create(
                event=event, channel=channel.key, recipient_ref=recipient.ref,
            )
            if is_new:
                created.append(log)
    return created
