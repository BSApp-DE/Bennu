"""Kurze Hinweistexte (Issue #212): deutsch, mit Link, nur öffentliche Daten.

Nie Inhalte interner Nachrichten; bei ``INTERNAL_MESSAGE`` nur ein allgemeiner Hinweis."""
from django.conf import settings

from wettkampf.models import Match

from .channels.base import Notice
from .models import EventType


def _url(path: str) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}{path}"


def team_name(team) -> str:
    """Wie die öffentliche API: Nummer 1 ohne Zusatz, ab Nummer 2 mit Nummer."""
    if team is None:
        return 'offen'
    return team.verein.name if team.nummer == 1 else f'{team.verein.name} {team.nummer}'


def home_away(pair):
    """Heim = ungerade Scheibennummer (Konvention der öffentlichen API)."""
    home = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
    away = next(m for m in pair if m is not home)
    return home, away


def build_notice(event) -> Notice:
    liga = event.league
    if event.type == EventType.MATCH_FINAL:
        match = event.match
        pair = list(
            Match.objects.filter(
                wettkampftag_id=match.wettkampftag_id, nr=match.nr, begegnung=match.begegnung,
            ).select_related('mannschaft__verein').order_by('scheibennummer')
        )
        home, away = home_away(pair) if len(pair) == 2 else (match, match)
        text = (
            f'Begegnung beendet ({liga.name}, Tag {match.wettkampftag.tag}): '
            f'{team_name(home.mannschaft)} {home.satzpunkte}:{away.satzpunkte} {team_name(away.mannschaft)}'
        )
        return Notice(text, _url(f'/ligen/{liga.pk}/match/{home.pk}'))
    if event.type == EventType.MATCHDAY_RESULT:
        wt = event.match_day
        return Notice(
            f'Wettkampftag {wt.tag} der Liga {liga.name} ist abgeschlossen – die Tabelle ist aktualisiert.',
            _url(f'/ligen/{liga.pk}'),
        )
    if event.type == EventType.MATCHDAY_REMINDER:
        wt = event.match_day
        details = ', '.join(x for x in (wt.ortsname, f'Beginn {wt.beginn}' if wt.beginn else '') if x)
        text = f'Morgen ist Wettkampftag {wt.tag} der Liga {liga.name}' + (f' ({details})' if details else '') + '.'
        return Notice(text, _url(f'/ligen/{liga.pk}'))
    if event.unread_count:
        text = (f'Du hast {event.unread_count} ungelesene Nachrichten in der BSApp.'
                if event.unread_count > 1 else 'Du hast 1 ungelesene Nachricht in der BSApp.')
        return Notice(text, _url('/nachrichten'))
    return Notice('Du hast eine neue Nachricht in der BSApp.', _url('/nachrichten'))
