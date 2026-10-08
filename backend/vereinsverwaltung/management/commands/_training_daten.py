"""
Deterministische Ergebnisdaten für die Schulungsübungen (`seed_training_uebung`).

Reine Python-Logik ohne Django-Import: sowohl der Seed (schreibt Passen in die DB) als auch
der PDF-Generator (`training_pdfs`, druckt ausgefüllte Papier-Schusszettel) nutzen sie — so
stimmen die Papierzettel in Übung 6 garantiert mit den Seed-Ergebnissen aus Übung 7/8 überein.
"""

import random

SCHUETZEN_PRO_SATZ = 3
MAX_SAETZE = 5

# Ringabzug-Demo (Übung 6): Begegnung (Runde, Begegnung) → {'home'|'away': {Satz: Ringe}}.
# Den Abzug gibt es fachlich nur in einer Höhe: 10 Ringe. Er wird bewusst in der ersten Runde
# eingetragen, damit die Teilnehmer das Feld am Schusszettel einmal selbst benutzen müssen.
RINGABZUG = 10
STRAFPUNKTE = {
    (1, 2): {'away': {2: RINGABZUG}},
}


# Satz-Vorgaben für einzelne Begegnungen: je Satz wer ihn gewinnt (H = Heim, A = Gast, U = unentschieden).
# Match 4, Begegnung #1 (SC Demobogen – SV Trainingsheim) endet 6:4 für Demobogen. Dadurch liegen am Ende
# SV Trainingsheim und BSC Übungsplatz in Matchpunkten UND Satzpunkt-Differenz gleichauf (Platz 2/3): In der
# Tabelle erscheint der Stern (manueller Vorteil) — Stoff für Übung 8. Match 1–3 bleiben unverändert, damit
# Übung 6 und 7 nicht betroffen sind. Pfeilwerte werden weiterhin aus dem Zufallsgenerator gezogen, bis sie
# zur Vorgabe passen (deterministisch, pro Begegnung eigener Generator).
SATZ_VORGABEN = {
    (4, 1): ['H', 'A', 'H', 'A', 'H'],
}


def _pfeile(rng) -> tuple[int, int]:
    """Zwei Pfeilwerte eines Schützen, immer erst der höhere, dann der niedrigere (z. B. 9, 7)."""
    p1, p2 = rng.randint(5, 10), rng.randint(5, 10)
    return max(p1, p2), min(p1, p2)


def _satzsumme(arrows: list[tuple[int, int]], straf: int) -> int:
    return max(0, sum(a + b for a, b in arrows) - straf)


def begegnung_saetze(runde: int, begegnung: int) -> dict:
    """Pfeilwerte einer Begegnung (Satzsystem, Recurve): bis 5 Sätze, je Schütze 2 Pfeile.

    Rückgabe::

        {
          'saetze': [{'home': [(p1, p2)] * 3, 'away': [(p1, p2)] * 3}, ...],
          'strafpunkte': {'home': [s1..s5], 'away': [s1..s5]},
        }

    Gespielt wird, bis eine Seite 6 Satzpunkte hat (Sieg 2 / Gleichstand 1 je Seite) —
    bei 5:5 nach 5 Sätzen ist die Begegnung unentschieden (wie im Backend).
    """
    rng = random.Random(f'training-{runde}-{begegnung}')
    straf_def = STRAFPUNKTE.get((runde, begegnung), {})
    straf = {
        seite: [straf_def.get(seite, {}).get(satz, 0) for satz in range(1, MAX_SAETZE + 1)]
        for seite in ('home', 'away')
    }

    saetze = []
    sp_home = sp_away = 0
    for satz_nr in range(1, MAX_SAETZE + 1):
        vorgabe = SATZ_VORGABEN.get((runde, begegnung), [])
        soll = vorgabe[satz_nr - 1] if satz_nr <= len(vorgabe) else None
        while True:
            home = [_pfeile(rng) for _ in range(SCHUETZEN_PRO_SATZ)]
            away = [_pfeile(rng) for _ in range(SCHUETZEN_PRO_SATZ)]
            s_home = _satzsumme(home, straf['home'][satz_nr - 1])
            s_away = _satzsumme(away, straf['away'][satz_nr - 1])
            ist = 'H' if s_home > s_away else ('A' if s_away > s_home else 'U')
            if soll is None or ist == soll:
                break
        saetze.append({'home': home, 'away': away})
        if s_home > s_away:
            sp_home += 2
        elif s_away > s_home:
            sp_away += 2
        else:
            sp_home += 1
            sp_away += 1
        if sp_home >= 6 or sp_away >= 6:
            break

    return {'saetze': saetze, 'strafpunkte': straf}


def satzsummen(daten: dict) -> list[tuple[int, int]]:
    """(Summe Heim, Summe Gast) je gespieltem Satz, inkl. Abzug der Strafpunkte."""
    return [
        (
            _satzsumme(satz['home'], daten['strafpunkte']['home'][i]),
            _satzsumme(satz['away'], daten['strafpunkte']['away'][i]),
        )
        for i, satz in enumerate(daten['saetze'])
    ]


def satz_und_matchpunkte(daten: dict) -> tuple[int, int, int, int]:
    """(Satzpunkte Heim, Satzpunkte Gast, Matchpunkte Heim, Matchpunkte Gast) wie im Backend."""
    sp_home = sp_away = 0
    for s_home, s_away in satzsummen(daten):
        if s_home > s_away:
            sp_home += 2
        elif s_away > s_home:
            sp_away += 2
        else:
            sp_home += 1
            sp_away += 1
    if sp_home >= 6:
        return sp_home, sp_away, 2, 0
    if sp_away >= 6:
        return sp_home, sp_away, 0, 2
    return sp_home, sp_away, 1, 1
