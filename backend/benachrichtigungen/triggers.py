"""Fachliche Auslöser (Issue #212). Best effort: wirft nie und darf Speichern von Ergebnissen
nie scheitern lassen. Doppel-Events verhindert der ``dedupe_key`` (enthält das Ergebnis, eine
Korrektur erzeugt also ein neues Ereignis)."""
import hashlib
import logging
import sys

from django.conf import settings

from wettkampf.models import Match

from .channels.base import get_channels
from .dispatch import emit_event
from .models import EventType
from .notices import home_away
from .tasks import fan_out_event_task

logger = logging.getLogger('benachrichtigungen')


def _triggers_enabled() -> bool:
    """In der Test-Suite aus (sonst liefen sie in jedem Schusszettel-Test mit); Tests des Features
    schalten sie per ``override_settings(NOTIFICATION_TRIGGERS=True)`` ein."""
    explicit = getattr(settings, 'NOTIFICATION_TRIGGERS', None)
    return explicit if explicit is not None else 'test' not in sys.argv


def notify_match_saved(match_a: Match, match_b: Match) -> None:
    """Nach dem Speichern einer Begegnung (beide Matches mit berechneten Punkten) aufrufen."""
    if not _triggers_enabled() or not get_channels():
        return
    try:
        _notify_match_saved(match_a, match_b)
    except Exception:  # noqa: BLE001 — Auslöser dürfen den Request nie scheitern lassen
        logger.exception('Benachrichtigung für Match %s konnte nicht erzeugt werden', match_a.pk)


def _notify_match_saved(match_a: Match, match_b: Match) -> None:
    if match_a.matchpunkte is None or match_b.matchpunkte is None:
        return  # Begegnung noch nicht entschieden
    home, away = home_away([match_a, match_b])
    wt = home.wettkampftag
    liga_id = wt.veranstaltung.liga_id
    event, created = emit_event(
        dedupe_key=(f'match_final:{home.pk}:{home.satzpunkte}-{away.satzpunkte}:'
                    f'{home.matchpunkte}-{away.matchpunkte}'),
        type=EventType.MATCH_FINAL, league_id=liga_id, match=home, match_day=wt,
    )
    if created:
        fan_out_event_task(event.pk)

    rows = list(Match.objects.filter(wettkampftag=wt).order_by('pk').values_list(
        'pk', 'satzpunkte', 'matchpunkte'))
    if rows and all(mp is not None for _, _, mp in rows):
        digest = hashlib.sha1(';'.join(f'{pk}:{sp}:{mp}' for pk, sp, mp in rows).encode()).hexdigest()[:16]
        event, created = emit_event(
            dedupe_key=f'matchday_result:{wt.pk}:{digest}',
            type=EventType.MATCHDAY_RESULT, league_id=liga_id, match_day=wt,
        )
        if created:
            fan_out_event_task(event.pk)
