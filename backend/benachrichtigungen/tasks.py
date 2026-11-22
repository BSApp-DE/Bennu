"""Huey-Tasks der Benachrichtigungen (Issue #212).

Die Logik steckt in reinen Funktionen (``fan_out_event``, ``deliver``,
``create_matchday_reminders``), testbar ohne Huey/Redis wie in ``nachrichten/tasks.py``; die
``@db_task``/``@db_periodic_task``-Varianten sind dünne Wrapper. Läuft im ``worker``-Service.
Geloggt werden nur IDs und Fehlerklassen — nie Nachrichteninhalt oder Token.
"""
import datetime
import logging
import time

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from huey import crontab
from huey.contrib.djhuey import db_periodic_task, db_task

from .channels.base import (
    DeliverySkipped, RateLimited, Recipient, RecipientBlocked, get_channel, get_channels,
)
from .dispatch import dispatch_event, emit_event
from .models import DeliveryLog, EventType, NotificationEvent
from .notices import build_notice

logger = logging.getLogger('benachrichtigungen')

MAX_ATTEMPTS = 3
BACKOFF_BASE_SECONDS = 30
SEND_RATE_PER_SECOND = 25  # Telegram erlaubt ~30 Nachrichten/s global


def backoff_seconds(attempts: int) -> int:
    """Exponentiell nach dem n-ten fehlgeschlagenen Versuch: 30 s, 60 s, 120 s …"""
    return BACKOFF_BASE_SECONDS * 2 ** (attempts - 1)


def acquire_send_slot() -> bool:
    """Globale Drosselung über den geteilten Cache: höchstens ``SEND_RATE_PER_SECOND`` je Sekunde."""
    key = f'notif_send:{int(time.time())}'
    cache.add(key, 0, timeout=5)
    try:
        return cache.incr(key) <= SEND_RATE_PER_SECOND
    except ValueError:  # Key zwischenzeitlich abgelaufen
        cache.set(key, 1, timeout=5)
        return True


def _finish(log: DeliveryLog, status: str, error_code: str = '', attempts: int | None = None) -> None:
    log.status = status
    log.error_code = error_code
    if attempts is not None:
        log.attempts = attempts
    log.save(update_fields=['status', 'error_code', 'attempts', 'updated_at'])


def deliver(delivery_id: int) -> tuple[str, int]:
    """Stellt einen ``DeliveryLog``-Auftrag zu. Gibt ``(Ergebnis, Verzögerung)`` zurück; Ergebnis
    ist ``sent|skipped|failed|retry|throttled|noop``, die Verzögerung (Sekunden) nur bei ``retry``
    und ``throttled`` > 0 — dann muss der Aufrufer neu einplanen."""
    log = DeliveryLog.objects.select_related(
        'event__league', 'event__match__wettkampftag', 'event__match_day',
    ).filter(pk=delivery_id).first()
    if log is None or log.status != DeliveryLog.Status.PENDING:
        return 'noop', 0
    channel = get_channel(log.channel)
    if channel is None or not channel.is_enabled():
        _finish(log, DeliveryLog.Status.SKIPPED, 'channel_disabled')
        return 'skipped', 0
    if not acquire_send_slot():
        return 'throttled', 1  # zählt nicht als Versuch

    attempts = log.attempts + 1
    try:
        channel.send(Recipient(log.channel, log.recipient_ref), build_notice(log.event))
    except DeliverySkipped:
        _finish(log, DeliveryLog.Status.SKIPPED, 'skipped', attempts)
        return 'skipped', 0
    except RecipientBlocked:
        _finish(log, DeliveryLog.Status.FAILED, 'blocked', attempts)  # kein Retry
        return 'failed', 0
    except RateLimited as e:
        code, delay = 'rate_limited', max(e.retry_after, backoff_seconds(attempts))
    except Exception as e:  # noqa: BLE001 — nur Klassenname, nie Meldung (könnte Token/Inhalt enthalten)
        code, delay = f'error_{type(e).__name__}'[:50], backoff_seconds(attempts)
    else:
        _finish(log, DeliveryLog.Status.SENT, '', attempts)
        return 'sent', 0

    if attempts >= MAX_ATTEMPTS:
        _finish(log, DeliveryLog.Status.FAILED, code, attempts)
        logger.warning('Zustellung %s endgültig fehlgeschlagen (%s)', delivery_id, code)
        return 'failed', 0
    _finish(log, DeliveryLog.Status.PENDING, code, attempts)
    return 'retry', delay


def _schedule_send(delivery_id: int, delay: int) -> None:
    if settings.HUEY.get('immediate'):
        return  # Dev/Tests: kein verzögerter Lauf möglich, der Auftrag bleibt PENDING
    send_notification_task.schedule(args=(delivery_id,), delay=delay)


def fan_out_event(event_id: int) -> int:
    """Legt je Empfänger/Kanal einen Auftrag an und stößt den Versand an; gibt die Anzahl zurück."""
    event = NotificationEvent.objects.filter(pk=event_id).first()
    if event is None:
        return 0
    logs = dispatch_event(event)
    for log in logs:
        send_notification_task(log.pk)
    return len(logs)


def create_matchday_reminders(today: datetime.date | None = None) -> int:
    """Erinnerung für alle Wettkampftage von morgen (je Tag und Datum genau einmal)."""
    from wettkampf.models import Wettkampftag

    if not get_channels():
        return 0
    tomorrow = (today or timezone.localdate()) + datetime.timedelta(days=1)
    created_count = 0
    for wt in Wettkampftag.objects.filter(datum=tomorrow).select_related('veranstaltung'):
        event, created = emit_event(
            dedupe_key=f'matchday_reminder:{wt.pk}:{wt.datum.isoformat()}',
            type=EventType.MATCHDAY_REMINDER,
            league_id=wt.veranstaltung.liga_id, match_day=wt,
        )
        if created:
            fan_out_event_task(event.pk)
            created_count += 1
    return created_count


@db_task()
def fan_out_event_task(event_id: int):
    fan_out_event(event_id)


@db_task()
def send_notification_task(delivery_id: int):
    outcome, delay = deliver(delivery_id)
    if outcome in ('retry', 'throttled'):
        _schedule_send(delivery_id, delay)


# Täglich 16:00 UTC (≈ 17/18 Uhr Berlin): Erinnerung am Vortag des Wettkampftags.
@db_periodic_task(crontab(hour=16, minute=0))
def matchday_reminders_task():
    create_matchday_reminders()
