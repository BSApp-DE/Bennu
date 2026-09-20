"""Geteilte Bracket-Assembly-Logik für KO-System-Ligen (Issue #59).

Runden-Labelling (VF/HF/Finale/„Spiel um Platz 3") und Bronze-vor-Gold-Sortierung waren
ursprünglich inline in `public_api.get_bracket` — hierher ausgelagert, damit sowohl der
öffentliche Bracket-Endpoint als auch der Finalbaum-Druck (`druckvorlage._finalbaum_druckdaten`)
dieselbe Business-Logik nutzen, statt sie zu duplizieren.
"""
from collections import defaultdict

from ninja.errors import HttpError

from ..models import Match, Veranstaltung, Wettkampftag

_KO_RUNDEN_LABELS: dict[int, dict[int, str]] = {
    # Bronze-Finale hat die niedrigere Rundennummer (zuerst gespielt), Gold-Finale die höchste.
    4: {1: 'Halbfinale', 2: 'Spiel um Platz 3', 3: 'Finale'},
    8: {1: 'Viertelfinale', 2: 'Halbfinale', 3: 'Spiel um Platz 3', 4: 'Finale'},
}


def ko_round_labels(groesse: int, max_round: int) -> dict[int, str]:
    if groesse in _KO_RUNDEN_LABELS:
        return _KO_RUNDEN_LABELS[groesse]
    labels: dict[int, str] = {}
    for nr in range(1, max_round + 1):
        if nr == max_round:
            labels[nr] = 'Finale'
        elif nr == max_round - 1:
            labels[nr] = 'Spiel um Platz 3'
        elif nr == max_round - 2:
            labels[nr] = 'Halbfinale'
        elif nr == max_round - 3:
            labels[nr] = 'Viertelfinale'
        else:
            labels[nr] = f'Runde {nr}'
    return labels


def assemble_bracket(va: Veranstaltung) -> dict:
    """Baut die Runden-/Begegnungs-Struktur für den KO-Turnierbaum einer Veranstaltung.

    Nutzt den ersten Wettkampftag der Veranstaltung (KO-Ligen haben genau einen). Wirft
    `HttpError(404)`, wenn noch kein Wettkampftag existiert — dieselbe Semantik wie bisher in
    `get_bracket`. Rückgabe: `{'groesse': int, 'runden': [...]}`, Bronze-Finale immer am Ende der
    Liste (rechter Rand der Baum-Darstellung), auch wenn seine Rundennummer niedriger ist als die
    des Gold-Finales.
    """
    wtag = Wettkampftag.objects.filter(veranstaltung=va).first()
    if wtag is None:
        raise HttpError(404, 'Kein Wettkampftag vorhanden')

    matches = list(
        Match.objects.filter(wettkampftag=wtag)
        .select_related(
            'mannschaft__verein',
            'bracket_parent_home',
            'bracket_parent_away',
        )
        .order_by('nr', 'begegnung', 'scheibennummer')
    )
    if not matches:
        return {'groesse': va.groesse, 'runden': []}

    max_round = max(m.nr for m in matches)
    f3_nr = max_round - 1  # Bronze-Finale hat immer die niedrigere Rundennummer
    runden_labels = ko_round_labels(va.groesse, max_round)

    grouped: dict = defaultdict(list)
    for m in matches:
        grouped[(m.nr, m.begegnung)].append(m)

    runden_map: dict[int, list] = defaultdict(list)
    for (nr, beg), pair in sorted(grouped.items()):
        if len(pair) != 2:
            continue
        heim = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
        gast = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])
        ist_f3 = (nr == f3_nr)

        def _mannschaft_name(m):
            if not m.mannschaft:
                return None
            return f'{m.mannschaft.verein.name} {m.mannschaft.nummer}'

        def _placeholder(m, parent_match, ist_f3_runde, labels):
            if m.mannschaft_id is not None or parent_match is None:
                return None
            p_label = labels.get(parent_match.nr, f'Runde {parent_match.nr}')
            qualifier = 'Verlierer aus' if ist_f3_runde else 'Sieger aus'
            return f'{qualifier} {p_label} {parent_match.begegnung}'

        def _ist_sieger(m, opp):
            if m.matchpunkte is None or opp.matchpunkte is None:
                return False
            return m.matchpunkte > opp.matchpunkte

        stechen = (
            heim.satzpunkte is not None
            and heim.satzpunkte == 5
            and gast.satzpunkte is not None
            and gast.satzpunkte == 5
            and heim.matchpunkte is None
            and heim.vorteil_heim is None
        )

        runden_map[nr].append({
            'match_id': heim.id,
            'nr': nr,
            'begegnung': beg,
            'heim': {
                'mannschaft_id': heim.mannschaft_id,
                'mannschaft_name': _mannschaft_name(heim),
                'placeholder': _placeholder(heim, heim.bracket_parent_home, ist_f3, runden_labels),
                'satzpunkte': heim.satzpunkte,
                'matchpunkte': heim.matchpunkte,
                'ist_sieger': _ist_sieger(heim, gast),
            },
            'gast': {
                'mannschaft_id': gast.mannschaft_id,
                'mannschaft_name': _mannschaft_name(gast),
                'placeholder': _placeholder(gast, heim.bracket_parent_away, ist_f3, runden_labels),
                'satzpunkte': gast.satzpunkte,
                'matchpunkte': gast.matchpunkte,
                'ist_sieger': _ist_sieger(gast, heim),
            },
            'stechen_ausstehend': stechen,
            'bracket_parent_home_id': heim.bracket_parent_home_id,
            'bracket_parent_away_id': heim.bracket_parent_away_id,
        })

    runden_raw = [
        {
            'nr': nr,
            'label': runden_labels.get(nr, f'Runde {nr}'),
            'ist_f3_runde': (nr == f3_nr),
            'matches': runden_map[nr],
        }
        for nr in sorted(runden_map.keys())
    ]
    # Bracket-Darstellung: Bronze-Finale (F3) immer am rechten Rand,
    # auch wenn die Rundennummer niedriger ist als die des Gold-Finales.
    runden = sorted(runden_raw, key=lambda r: (1 if r['ist_f3_runde'] else 0, r['nr']))

    return {'groesse': va.groesse, 'runden': runden}
