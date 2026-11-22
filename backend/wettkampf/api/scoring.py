"""Reine Berechnungs- und Scoring-Logik ohne API-Layer."""
import functools
from collections import defaultdict
from typing import NamedTuple

from django.db.models import Max
from ninja.errors import HttpError

from ..models import Liga, Match, MannschaftVorteil, Mannschaftsmitglied, Passe, Wettkampftag, Mannschaft


def ersetze_passen(match: Match, eintraege: list[tuple]) -> None:
    """
    Ersetzt alle Passen eines Matches durch ``eintraege`` = [(mannschaftsmitglied_id, lfd_nr, pfeil1, pfeil2)].

    Validiert zuerst, löscht erst danach. Muss vom Aufrufer in ``transaction.atomic()`` laufen,
    damit ein Fehler beim Anlegen die bisherigen Passen nicht verloren gehen lässt.
    """
    mm_ids = {e[0] for e in eintraege}
    gueltig = {
        mm.id: mm for mm in Mannschaftsmitglied.objects.filter(id__in=mm_ids, mannschaft_id=match.mannschaft_id)
    } if match.mannschaft_id else {}
    if mm_ids - gueltig.keys():
        raise HttpError(404, 'Schütze gehört nicht zur Mannschaft des Matches')
    if len({(e[0], e[1]) for e in eintraege}) != len(eintraege):
        raise HttpError(400, 'Doppelte Passe (Schütze und laufende Nummer) im Schusszettel')
    Passe.objects.filter(match=match).delete()
    Passe.objects.bulk_create([
        Passe(match=match, mannschaftsmitglied=gueltig[mm_id], lfd_nr=lfd_nr,
              ringzahl_pfeil1=p1, ringzahl_pfeil2=p2)
        for mm_id, lfd_nr, p1, p2 in eintraege
    ])


def _passe_out(p: Passe) -> dict:
    vm = p.mannschaftsmitglied.vereinsmitglied
    return {
        'id': p.id,
        'match_id': p.match_id,
        'team_member_id': p.mannschaftsmitglied_id,
        'member_name': f'{vm.vorname} {vm.nachname}',
        'back_number': p.mannschaftsmitglied.rueckennummer,
        'sequence_number': p.lfd_nr,
        'ring_value_arrow1': p.ringzahl_pfeil1,
        'ring_value_arrow2': p.ringzahl_pfeil2,
    }


def _match_out(m: Match) -> dict:
    name = None
    if m.mannschaft_id:
        try:
            name = f'{m.mannschaft.verein.name} {m.mannschaft.nummer}'
        except Exception:
            pass
    passen = []
    if hasattr(m, '_prefetched_objects_cache') and 'passen' in m._prefetched_objects_cache:
        passen = [_passe_out(p) for p in m.passen.all()]
    return {
        'id': m.id,
        'match_day_id': m.wettkampftag_id,
        'number': m.nr,
        'pairing': m.begegnung,
        'team_id': m.mannschaft_id,
        'team_name': name,
        'target_number': m.scheibennummer,
        'set_points': m.satzpunkte,
        'match_points': m.matchpunkte,
        'penalty_points_set1': m.strafpunkte_satz1,
        'penalty_points_set2': m.strafpunkte_satz2,
        'penalty_points_set3': m.strafpunkte_satz3,
        'penalty_points_set4': m.strafpunkte_satz4,
        'penalty_points_set5': m.strafpunkte_satz5,
        'volleys': passen,
        'bracket_parent_home_id': m.bracket_parent_home_id,
        'bracket_parent_away_id': m.bracket_parent_away_id,
        'advantage_home': m.vorteil_heim,
        'shoot_off_pending': m.stechen_ausstehend,
    }


def _match_out_with_passen(m: Match) -> dict:
    name = None
    if m.mannschaft_id:
        try:
            name = f'{m.mannschaft.verein.name} {m.mannschaft.nummer}'
        except Exception:
            pass
    return {
        'id': m.id,
        'match_day_id': m.wettkampftag_id,
        'number': m.nr,
        'pairing': m.begegnung,
        'team_id': m.mannschaft_id,
        'team_name': name,
        'target_number': m.scheibennummer,
        'set_points': m.satzpunkte,
        'match_points': m.matchpunkte,
        'penalty_points_set1': m.strafpunkte_satz1,
        'penalty_points_set2': m.strafpunkte_satz2,
        'penalty_points_set3': m.strafpunkte_satz3,
        'penalty_points_set4': m.strafpunkte_satz4,
        'penalty_points_set5': m.strafpunkte_satz5,
        'volleys': [_passe_out(p) for p in m.passen.all()],
        'bracket_parent_home_id': m.bracket_parent_home_id,
        'bracket_parent_away_id': m.bracket_parent_away_id,
        'advantage_home': m.vorteil_heim,
        'shoot_off_pending': m.stechen_ausstehend,
    }


def _calc_satz_summe(match: Match, satz_nr: int, passen_by_match: dict) -> int | None:
    """Ringzahlsumme für einen Satz. None wenn Daten fehlen."""
    passen = [p for p in passen_by_match.get(match.id, []) if p.lfd_nr == satz_nr]
    if not passen:
        return None
    total = 0
    for p in passen:
        if p.ringzahl_pfeil1 is None or p.ringzahl_pfeil2 is None:
            return None
        total += p.ringzahl_pfeil1 + p.ringzahl_pfeil2
    straf = getattr(match, f'strafpunkte_satz{satz_nr}') or 0
    return max(0, total - straf)


def _satzpunkte_je_satz(
        match_home: Match, match_away: Match, passen_by_match: dict
) -> list[tuple[int, int] | None]:
    """Satzpunkte (Heim, Gast) je Satz 1-5: Sieg 2, bei Gleichstand 1:1 (nur wenn beide > 0),
    sonst 0. None für Sätze, deren Ringzahlen noch nicht vollständig erfasst sind."""
    result: list[tuple[int, int] | None] = []
    for satz in range(1, 6):
        s_home = _calc_satz_summe(match_home, satz, passen_by_match)
        s_away = _calc_satz_summe(match_away, satz, passen_by_match)
        if s_home is None or s_away is None:
            result.append(None)
        elif s_home > s_away:
            result.append((2, 0))
        elif s_away > s_home:
            result.append((0, 2))
        elif s_home > 0 and s_away > 0:
            result.append((1, 1))
        else:
            result.append((0, 0))
    return result


def _calc_satzpunkte_only(match_home: Match, match_away: Match) -> tuple[int, int]:
    """Berechnet Satzpunkte beider Matches ohne zu speichern. Gibt (sp_home, sp_away)."""
    passen_by_match: dict = defaultdict(list)
    for p in Passe.objects.filter(
            match__in=[match_home, match_away]
    ).select_related('mannschaftsmitglied'):
        passen_by_match[p.match_id].append(p)

    sp_home, sp_away = 0, 0
    for punkte in _satzpunkte_je_satz(match_home, match_away, passen_by_match):
        if punkte is None:
            continue
        sp_home += punkte[0]
        sp_away += punkte[1]

    return sp_home, sp_away


def _calc_und_speichere_punkte(match_home: Match, match_away: Match) -> None:
    """Berechnet Satz- und Matchpunkte für beide Matches und speichert sie."""
    sp_home, sp_away = _calc_satzpunkte_only(match_home, match_away)

    match_home.satzpunkte = sp_home
    match_away.satzpunkte = sp_away

    if sp_home >= 6:
        match_home.matchpunkte = 2
        match_away.matchpunkte = 0
    elif sp_away >= 6:
        match_home.matchpunkte = 0
        match_away.matchpunkte = 2
    elif sp_home == 5 and sp_away == 5:
        vh = match_home.vorteil_heim
        if vh is not None:
            match_home.matchpunkte = 1 if vh else 0
            match_away.matchpunkte = 0 if vh else 1
        else:
            is_ko = _is_ko_match(match_home)
            if is_ko:
                match_home.matchpunkte = None
                match_away.matchpunkte = None
            else:
                match_home.matchpunkte = 1
                match_away.matchpunkte = 1
    else:
        match_home.matchpunkte = None
        match_away.matchpunkte = None

    match_home.save(update_fields=['satzpunkte', 'matchpunkte'])
    match_away.save(update_fields=['satzpunkte', 'matchpunkte'])


def _is_ko_match(match: Match) -> bool:
    return match.wettkampftag.veranstaltung.liga.modus == Liga.Modus.KOSYSTEM


def _is_ko_wettkampftag(wtag: Wettkampftag) -> bool:
    return wtag.veranstaltung.liga.modus == Liga.Modus.KOSYSTEM


def _get_encounter_winner_loser(parent_match: Match) -> tuple:
    pair = list(
        Match.objects.filter(
            wettkampftag_id=parent_match.wettkampftag_id,
            nr=parent_match.nr,
            begegnung=parent_match.begegnung,
        ).select_related('mannschaft').order_by('scheibennummer')
    )
    if len(pair) != 2:
        return None, None
    home, away = pair[0], pair[1]

    mp_home = home.matchpunkte or -1
    mp_away = away.matchpunkte or -1

    if mp_home > mp_away:
        return home.mannschaft, away.mannschaft
    elif mp_away > mp_home:
        return away.mannschaft, home.mannschaft
    elif home.vorteil_heim is True:
        return home.mannschaft, away.mannschaft
    elif home.vorteil_heim is False:
        return away.mannschaft, home.mannschaft
    else:
        return None, None


def _advance_bracket_round(
        wtag: Wettkampftag,
        highest_scored: int,
        dry_run: bool = False,
) -> tuple[int, list[int]]:
    all_matches = list(
        Match.objects.filter(wettkampftag=wtag)
        .select_related('mannschaft')
        .order_by('nr', 'begegnung', 'scheibennummer')
    )

    matches_by_round: dict[int, list[Match]] = defaultdict(list)
    for m in all_matches:
        matches_by_round[m.nr].append(m)

    if highest_scored not in matches_by_round or highest_scored + 1 not in matches_by_round:
        raise HttpError(400, 'Keine nächste Runde vorhanden')

    for m in matches_by_round[highest_scored]:
        if m.stechen_ausstehend:
            raise HttpError(
                400,
                f'Stechen ausstehend in Begegnung R{m.nr}/B{m.begegnung} (Match {m.id})',
            )

    parent_winners: dict[int, Mannschaft] = {}
    parent_losers: dict[int, Mannschaft] = {}
    for m in matches_by_round[highest_scored]:
        winner, loser = _get_encounter_winner_loser(m)
        if winner is None or loser is None:
            raise HttpError(
                400,
                f'Stechen ausstehend in Begegnung R{m.nr}/B{m.begegnung}',
            )
        parent_winners[m.id] = winner
        parent_losers[m.id] = loser

    target_round = highest_scored + 1
    gold_round = target_round + 1
    updated: list[int] = []

    # Detect finals step: Gold-Finale (gold_round) references the same parent matches as
    # the current completed round. In intermediate steps (e.g. QF→SF) the gold_round
    # matches point to a future round and their parent IDs won't overlap.
    current_match_ids = {m.id for m in matches_by_round[highest_scored]}
    gold_parent_ids: set[int] = set()
    for m in matches_by_round.get(gold_round, []):
        if m.bracket_parent_home_id:
            gold_parent_ids.add(m.bracket_parent_home_id)
        if m.bracket_parent_away_id:
            gold_parent_ids.add(m.bracket_parent_away_id)
    is_finals_advance = bool(gold_parent_ids & current_match_ids)

    if is_finals_advance:
        # target_round = Bronze-Finale (Verlierer), gold_round = Gold-Finale (Gewinner)
        for m in matches_by_round[target_round]:
            is_home = m.scheibennummer % 2 == 1
            parent_id = m.bracket_parent_home_id if is_home else m.bracket_parent_away_id
            if parent_id and parent_id in parent_losers:
                if not dry_run:
                    m.mannschaft = parent_losers[parent_id]
                    m.save(update_fields=['mannschaft'])
                updated.append(m.id)
        for m in matches_by_round.get(gold_round, []):
            is_home = m.scheibennummer % 2 == 1
            parent_id = m.bracket_parent_home_id if is_home else m.bracket_parent_away_id
            if parent_id and parent_id in parent_winners:
                if not dry_run:
                    m.mannschaft = parent_winners[parent_id]
                    m.save(update_fields=['mannschaft'])
                updated.append(m.id)
    else:
        # Intermediate round (e.g. QF→SF): Gewinner in target_round, gold_round ist kein Finale
        for m in matches_by_round[target_round]:
            is_home = m.scheibennummer % 2 == 1
            parent_id = m.bracket_parent_home_id if is_home else m.bracket_parent_away_id
            if parent_id and parent_id in parent_winners:
                if not dry_run:
                    m.mannschaft = parent_winners[parent_id]
                    m.save(update_fields=['mannschaft'])
                updated.append(m.id)

    return target_round, updated


def _get_ko_platzierung(veranstaltung) -> list[dict]:
    """Platzierung 1-4 für KO-Ligen aus den tatsächlichen Finalrunden-Ergebnissen
    (nicht aus _get_tabelle — siehe Issue #118). KO erlaubt nur einen Wettkampftag
    pro Veranstaltung, daher eindeutig bestimmbar."""
    wtag = Wettkampftag.objects.filter(veranstaltung=veranstaltung).first()
    if wtag is None:
        raise HttpError(400, 'Kein Wettkampftag vorhanden')

    max_round = Match.objects.filter(wettkampftag=wtag).aggregate(Max('nr'))['nr__max']
    if max_round is None or max_round < 2:
        raise HttpError(400, 'Kein vollständiger KO-Spielplan vorhanden')

    gold_match = Match.objects.filter(wettkampftag=wtag, nr=max_round, begegnung=1).first()
    bronze_match = Match.objects.filter(wettkampftag=wtag, nr=max_round - 1, begegnung=1).first()
    if gold_match is None or bronze_match is None:
        raise HttpError(400, 'Gold- oder Bronzefinale nicht vorhanden')

    gold_winner, gold_loser = _get_encounter_winner_loser(gold_match)
    bronze_winner, bronze_loser = _get_encounter_winner_loser(bronze_match)
    if None in (gold_winner, gold_loser, bronze_winner, bronze_loser):
        raise HttpError(400, 'Platzierung erst nach Abschluss von Gold- und Bronzefinale verfügbar')

    return [
        {'position': 1, 'mannschaft': gold_winner},
        {'position': 2, 'mannschaft': gold_loser},
        {'position': 3, 'mannschaft': bronze_winner},
        {'position': 4, 'mannschaft': bronze_loser},
    ]


def _matches_to_begegnungen(wtag: Wettkampftag) -> list[dict]:
    matches = (
        Match.objects.filter(wettkampftag=wtag)
        .select_related('mannschaft__verein')
        .prefetch_related('passen__mannschaftsmitglied__vereinsmitglied')
        .order_by('nr', 'scheibennummer')
    )
    grouped: dict = defaultdict(list)
    for m in matches:
        grouped[(m.nr, m.begegnung)].append(m)

    result = []
    for (nr, beg), pair in sorted(grouped.items()):
        if len(pair) != 2:
            continue
        home = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
        away = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])
        result.append({
            'number': nr,
            'pairing': beg,
            'match_home': _match_out_with_passen(home),
            'match_away': _match_out_with_passen(away),
        })
    return result


class _TabellenDaten(NamedTuple):
    """Für die Tabellenberechnung geladene Daten einer Veranstaltung (Issue #103)."""
    mannschaften: list[Mannschaft]
    # Sterne (MannschaftVorteil) je Wettkampftag-Nummer; Schlüssel = alle Tage der Veranstaltung (Issue #107)
    vorteil_je_tag: dict[int, set[int]]
    # gewertete Matches (matchpunkte gesetzt), sortiert nach wettkampftag_id, nr, begegnung
    matches: list[Match]
    passen_by_match: dict
    # Fester Stern-Kontext (expliziter Wettkampftag); None = aus `vorteil_je_tag` ableiten
    vorteil_fix: set[int] | None = None
    # `before_tag`, mit dem die Daten geladen wurden (gilt in `_berechne_tabelle`, wenn dort keiner übergeben wird)
    geladen_vor_tag: int | None = None


def _vorteil_ids(daten: _TabellenDaten, matches: list[Match], before_tag: int | None) -> set[int]:
    """Mannschaften mit Stern für den Stand vor `before_tag` (Issue #107).

    Ein Stern von Tag N gilt für den Stand nach Tag N und für die Vorbereitung von Tag N+1; ab
    Tag N+1 beginnt eine neue Wertung. Daher:
    - mit `before_tag`: Stern des unmittelbaren Vortags (`tag < before_tag`); Tag 1 hat keinen;
    - ohne `before_tag` (aktueller Stand): Stern des letzten Tags mit gewerteten Matches, damit ein
      bereits angelegter, noch leerer Folgetag ihn nicht verdeckt; Fallback: letzter Tag.
    Ein explizit angegebener Wettkampftag (`vorteil_fix`) hat Vorrang.
    """
    if daten.vorteil_fix is not None:
        return daten.vorteil_fix
    if before_tag is not None:
        tage = [t for t in daten.vorteil_je_tag if t < before_tag]
    else:
        tage = [m.wettkampftag.tag for m in matches] or list(daten.vorteil_je_tag)
    return daten.vorteil_je_tag.get(max(tage), set()) if tage else set()


def _lade_tabellen_daten(
        veranstaltung, vorteil_wettkampftag: Wettkampftag | None = None, before_tag: int | None = None,
) -> _TabellenDaten:
    """Lädt alles, was `_berechne_tabelle` braucht (Mannschaften, Vorteil, gewertete Matches, Passen).

    Mit `before_tag` werden nur Matches von Wettkampftagen mit `tag < before_tag` geladen (wie bisher
    `_get_tabelle`). Ohne `before_tag` kommen alle gewerteten Matches — dann lässt sich der Stand nach
    jedem Wettkampftag mit EINEM Ladevorgang berechnen (Tabellenverlauf), inklusive des je Stand
    passenden Sterns (Issue #107).
    """
    mannschaften = list(
        Mannschaft.objects.filter(veranstaltung=veranstaltung).select_related('verein')
    )

    vorteil_je_tag: dict[int, set[int]] = {
        tag: set() for tag in Wettkampftag.objects.filter(veranstaltung=veranstaltung).values_list('tag', flat=True)
    }
    vorteil_fix: set[int] | None = None
    for tag, mannschaft_id, wtag_id in MannschaftVorteil.objects.filter(
            wettkampftag__veranstaltung=veranstaltung
    ).values_list('wettkampftag__tag', 'mannschaft_id', 'wettkampftag_id'):
        vorteil_je_tag.setdefault(tag, set()).add(mannschaft_id)
        if vorteil_wettkampftag is not None and wtag_id == vorteil_wettkampftag.id:
            vorteil_fix = (vorteil_fix or set()) | {mannschaft_id}
    if vorteil_wettkampftag is not None and vorteil_fix is None:
        vorteil_fix = set()

    match_qs = Match.objects.filter(
        wettkampftag__veranstaltung=veranstaltung,
        matchpunkte__isnull=False,
    ).select_related('wettkampftag', 'mannschaft')
    if before_tag is not None:
        match_qs = match_qs.filter(wettkampftag__tag__lt=before_tag)
    matches = list(match_qs.order_by('wettkampftag_id', 'nr', 'begegnung'))

    passen_by_match: dict = defaultdict(list)
    for p in Passe.objects.filter(match__in=matches):
        passen_by_match[p.match_id].append(p)

    return _TabellenDaten(mannschaften, vorteil_je_tag, matches, passen_by_match, vorteil_fix, before_tag)


def _tabellen_stats(daten: _TabellenDaten, before_tag: int | None = None):
    """Statistik je Mannschaft aus bereits geladenen Daten (reine Berechnung, keine Queries).

    Liefert `(mannschaften, stats, head_to_head, vorteil_ids)`; `mannschaften` ist noch unsortiert.
    Vom Saison-Simulator (Issue #195) mitverwendet, damit Tabelle und Simulation dieselben
    Zahlen und Sortierregeln (`_tabellen_vergleich`) nutzen.
    """
    # Kopie: die Sortierung arbeitet in place und darf die geladenen Daten nicht verändern,
    # sonst hinge das Ergebnis bei Gleichstand von der Reihenfolge früherer Aufrufe ab.
    mannschaften = list(daten.mannschaften)
    passen_by_match = daten.passen_by_match
    matches = daten.matches
    if before_tag is not None:
        matches = [m for m in matches if m.wettkampftag.tag < before_tag]
    vorteil_ids = _vorteil_ids(daten, matches, before_tag if before_tag is not None else daten.geladen_vor_tag)

    stats: dict[int, dict] = {
        m.id: {
            'mp': 0, 'mp_neg': 0, 'sp_pos': 0, 'sp_neg': 0, 'sp_net': 0,
            'satz_summen': [], 'startposition': m.startposition,
        }
        for m in mannschaften
    }
    head_to_head: dict[tuple, tuple] = {}

    grouped: dict = defaultdict(list)
    for m in matches:
        grouped[(m.wettkampftag_id, m.nr, m.begegnung)].append(m)
        if m.mannschaft_id in stats:
            for satz_nr in range(1, 6):
                summe = _calc_satz_summe(m, satz_nr, passen_by_match)
                if summe is not None:
                    stats[m.mannschaft_id]['satz_summen'].append(summe)

    for pair in grouped.values():
        if len(pair) != 2:
            continue
        m1, m2 = pair[0], pair[1]
        mid1, mid2 = m1.mannschaft_id, m2.mannschaft_id
        sp1 = m1.satzpunkte or 0
        sp2 = m2.satzpunkte or 0
        if mid1 in stats:
            stats[mid1]['mp'] += m1.matchpunkte or 0
            stats[mid1]['mp_neg'] += m2.matchpunkte or 0
            stats[mid1]['sp_pos'] += sp1
            stats[mid1]['sp_neg'] += sp2
            stats[mid1]['sp_net'] += sp1 - sp2
        if mid2 in stats:
            stats[mid2]['mp'] += m2.matchpunkte or 0
            stats[mid2]['mp_neg'] += m1.matchpunkte or 0
            stats[mid2]['sp_pos'] += sp2
            stats[mid2]['sp_neg'] += sp1
            stats[mid2]['sp_net'] += sp2 - sp1
        if mid1 in stats and mid2 in stats:
            k12 = (mid1, mid2)
            k21 = (mid2, mid1)
            prev = head_to_head.get(k12, (0, 0))
            head_to_head[k12] = (prev[0] + (m1.matchpunkte or 0), prev[1] + (m2.matchpunkte or 0))
            head_to_head[k21] = (head_to_head[k12][1], head_to_head[k12][0])

    return mannschaften, stats, head_to_head, vorteil_ids


def _tabellen_vergleich(stats: dict, vorteil_ids: set, head_to_head: dict):
    """Vergleichsfunktion `cmp(id1, id2)` der Tabellenregeln: Matchpunkte, Satzdifferenz, Stern,
    Direktvergleich (Matchpunkte), Startposition. Arbeitet auf Mannschafts-IDs."""

    def _cmp(id1: int, id2: int) -> int:
        s1, s2 = stats[id1], stats[id2]
        if s1['mp'] != s2['mp']:
            return -1 if s1['mp'] > s2['mp'] else 1
        if s1['sp_net'] != s2['sp_net']:
            return -1 if s1['sp_net'] > s2['sp_net'] else 1
        v1, v2 = id1 in vorteil_ids, id2 in vorteil_ids
        if v1 != v2:
            return -1 if v1 else 1
        h2h = head_to_head.get((id1, id2), (0, 0))
        if h2h[0] != h2h[1]:
            return -1 if h2h[0] > h2h[1] else 1
        sp1 = s1.get('startposition') or 999
        sp2 = s2.get('startposition') or 999
        return -1 if sp1 < sp2 else (1 if sp1 > sp2 else 0)

    return _cmp


def _berechne_tabelle(daten: _TabellenDaten, before_tag: int | None = None) -> list[dict]:
    """Tabelle aus bereits geladenen Daten berechnen (reine Berechnung, keine Queries).

    `before_tag` berücksichtigt nur Matches von Wettkampftagen mit `tag < before_tag` (Filter im
    Speicher; bereits mit `before_tag` geladene Daten bleiben davon unberührt) und wählt den
    dazu passenden Stern (siehe `_vorteil_ids`).
    """
    mannschaften, stats, head_to_head, vorteil_ids = _tabellen_stats(daten, before_tag)
    cmp = _tabellen_vergleich(stats, vorteil_ids, head_to_head)
    mannschaften.sort(key=functools.cmp_to_key(lambda m1, m2: cmp(m1.id, m2.id)))

    def _avg_satz(mid: int) -> float | None:
        summen = stats[mid]['satz_summen']
        return round(sum(summen) / len(summen), 2) if summen else None

    return [
        {
            'position': pos,
            'mannschaft_id': m.id,
            'mannschaft_name': f'{m.verein.name} {m.nummer}',
            'verein_id': m.verein_id,
            'verein_name': m.verein.name,
            'matchpunkte': stats[m.id]['mp'],
            'matchpunkte_neg': stats[m.id]['mp_neg'],
            'satzpunkte_netto': stats[m.id]['sp_net'],
            'satzpunkte_pos': stats[m.id]['sp_pos'],
            'satzpunkte_neg': stats[m.id]['sp_neg'],
            'startposition': m.startposition,
            'avg_set_score': _avg_satz(m.id),
            'hat_vorteil': m.id in vorteil_ids,
        }
        for pos, m in enumerate(mannschaften, 1)
    ]



def _get_tabelle(
        veranstaltung, before_tag: int | None = None, vorteil_wettkampftag: Wettkampftag | None = None
) -> list[dict]:
    """Aktuelle Tabelle einer Veranstaltung berechnen.

    `vorteil_wettkampftag` bestimmt, welcher Wettkampftag-Kontext für den manuellen
    Tabellen-Vorteil (MannschaftVorteil) herangezogen wird. Ohne explizite Angabe gilt die
    Regel aus `_vorteil_ids` (Stern des Vortags bzw. des letzten Tags mit Ergebnissen, Issue #107).

    Seit Issue #103 besteht die Funktion aus `_lade_tabellen_daten` + `_berechne_tabelle`; sie
    liefert unverändert dasselbe Ergebnis. Wer mehrere Stände derselben Veranstaltung braucht
    (z. B. der Tabellenverlauf), lädt die Daten einmal und ruft `_berechne_tabelle` je Stand auf.
    """
    daten = _lade_tabellen_daten(veranstaltung, vorteil_wettkampftag, before_tag)
    return _berechne_tabelle(daten)


def _get_ranked_mannschaften(
        veranstaltung, before_tag: int, vorteil_wettkampftag: Wettkampftag | None = None
) -> list[Mannschaft]:
    """Mannschaften in Ranglistenreihenfolge für Spielplan-Erzeugung."""
    tabelle = _get_tabelle(veranstaltung, before_tag=before_tag, vorteil_wettkampftag=vorteil_wettkampftag)
    id_to_pos = {e['mannschaft_id']: e['position'] for e in tabelle}
    mannschaften = list(Mannschaft.objects.filter(veranstaltung=veranstaltung).select_related('verein'))

    if not any(stats['matchpunkte'] > 0 for stats in (tabelle or [])):
        mannschaften.sort(key=lambda m: (m.startposition or 999, m.id))
    else:
        mannschaften.sort(key=lambda m: id_to_pos.get(m.id, 999))

    return mannschaften


_TABELLE_API_KEYS = {
    'mannschaft_id': 'team_id', 'mannschaft_name': 'team_name', 'verein_id': 'club_id',
    'verein_name': 'club_name', 'matchpunkte': 'match_points', 'matchpunkte_neg': 'match_points_neg',
    'satzpunkte_netto': 'set_points_net', 'satzpunkte_pos': 'set_points_pos',
    'satzpunkte_neg': 'set_points_neg', 'startposition': 'start_position',
    'hat_vorteil': 'has_advantage',
}


def tabelle_api_out(rows: list[dict]) -> list[dict]:
    """Bildet die internen Tabellenzeilen (``_get_tabelle``, auch von Extern-API/Druckdaten genutzt,
    deshalb unverändert deutsch) auf die englischen Schema-Feldnamen der Web-API ab (Issue #207)."""
    return [{_TABELLE_API_KEYS.get(k, k): v for k, v in row.items()} for row in rows]
