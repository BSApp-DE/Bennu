"""Saison-Simulator: Wahrscheinlichkeit je Mannschaft und Endplatz (Issue #195).

Kern ist die reine Funktion :func:`simulate_season` (kein Request, keine DB, Zufall nur über den
übergebenen Seed). Der einzige ORM-Zugriff liegt in :func:`load_simulation_input`.

Modell
------
* Match: gemeinsames Matchmodell (`match_model`, Issue #191) — je Mannschaftspaar wird die Verteilung
  der **Endergebnisse** (Satzpunkte A:B) einmal vorberechnet und je Begegnung per kumulierter
  Verteilung + ``bisect`` gesampelt (Sieg 2:0 Matchpunkte, Unentschieden 1:1).
* Spielplan: je Resttag wird die Rangliste gebildet und nach dem Template gepaart
  (``ranked[home_pos-1]``, ``0`` = Freilos) — wie ``SpielplanController._create_satzsystem_spielplan``.
  Solange noch kein Matchpunkt vergeben ist, gilt die Startposition (wie ``_get_ranked_mannschaften``).
* Tabellenregeln: dieselbe Vergleichsfunktion wie die echte Tabelle (``_tabellen_vergleich``:
  Matchpunkte, Satzdifferenz, Direktvergleich, Startposition). **Der manuelle Vorteil (Stern) wird
  nicht simuliert**; nur wenn keine Resttage mehr offen sind, gilt die echte Tabelle inklusive Stern.
* Ein Wettkampftag mit mindestens einem gewerteten Match zählt als gespielt; Resttage sind nur Tage
  ganz ohne Ergebnisse.
* Nur Satzsystem-Ligen; K.-o.-Ligen werfen :class:`SimulationError`.

Laufzeit (Messung in ``tests/test_saison_simulation.py``): 8 Mannschaften, 7 Resttage mit
Einfachrunde (28 Begegnungen je Tag), 2000 Läufe ≈ 0,4 s CPU, ohne DB-Abfragen in der Schleife.
Deshalb nie im Request rechnen, sondern im Hintergrund bzw. mit gespeichertem Ergebnis/Cache.
"""
import functools
import logging
import random
import statistics
import zlib
from bisect import bisect_left
from dataclasses import dataclass, field
from itertools import accumulate

from django.utils import timezone

from .api._constants import _SPIELPLAENE
from .api.scoring import (
    _berechne_tabelle, _lade_tabellen_daten, _tabellen_stats, _tabellen_vergleich,
)
from .match_model import match_outcome, ring_distribution_from_moments, team_set_sums
from .models import Liga, SaisonSimulation, Veranstaltung, Wettkampftag

SIM_LAEUFE = 2000
SIM_MIN_SAETZE = 10  # Sätze je Mannschaft, sonst „zu wenig Daten“
SIM_MIN_STD = 1.0


class SimulationError(Exception):
    """Simulation nicht möglich (z. B. K.-o.-Liga, kein Spielplan-Template)."""


@dataclass(frozen=True)
class SimTeam:
    id: int
    set_mean: float  # Mittel der bisherigen Teamsätze (Ringe nach Strafpunkten)
    set_std: float
    set_count: int
    match_points: int = 0
    set_points_net: int = 0
    start_position: int | None = None


@dataclass(frozen=True)
class SimInput:
    teams: list[SimTeam]
    remaining_days: list[int]  # Wettkampftag-Nummern ohne Ergebnisse, aufsteigend
    template: list[tuple[int, int, int, int]]  # (nr, begegnung, home_pos, away_pos); 0 = Freilos
    # Direktvergleich bisher: (a, b) → (Matchpunkte a, Matchpunkte b)
    head_to_head: dict[tuple[int, int], tuple[int, int]] = field(default_factory=dict)
    current_order: list[int] = field(default_factory=list)  # echte Tabelle (Team-IDs, Platz 1 zuerst)
    promotion_places: int = 0
    relegation_places: int = 0
    last_played_day: int | None = None  # letzter Wettkampftag mit gewerteten Matches


@dataclass
class SimulationResult:
    runs: int
    seed: int
    enough_data: bool
    place_probabilities: dict[int, list[float]] = field(default_factory=dict)  # Prozent, Index 0 = Platz 1
    expected_place: dict[int, float] = field(default_factory=dict)
    promotion_probability: dict[int, float] = field(default_factory=dict)  # Prozent
    relegation_probability: dict[int, float] = field(default_factory=dict)  # Prozent


def _pair_tables(teams: list[SimTeam]) -> dict[tuple[int, int], tuple[list[float], list[tuple]]]:
    """Je geordnetem Paar (i, j) die kumulierte Endergebnis-Verteilung samt Ergebnissen
    ``(mp_i, mp_j, satzdifferenz_i)``. Die Verteilung wird je ungeordnetem Paar einmal berechnet."""
    pmfs = [ring_distribution_from_moments(t.set_mean, max(t.set_std, SIM_MIN_STD)) for t in teams]
    tables: dict = {}
    for i in range(len(teams)):
        for j in range(i + 1, len(teams)):
            finals = sorted(match_outcome(pmfs[i], pmfs[j])['finals'].items())
            outcomes = []
            for (a, b), _p in finals:
                outcomes.append((2, 0, a - b) if a > b else (0, 2, a - b) if a < b else (1, 1, 0))
            cum = list(accumulate(p for _k, p in finals))
            tables[(i, j)] = (cum, outcomes)
            tables[(j, i)] = (cum, [(mb, ma, -d) for ma, mb, d in outcomes])
    return tables


def _pairings(order: list[int], template) -> list[tuple[int, int]]:
    """Paarungen eines Tages: Template-Positionen auf die Rangliste abbilden, Freilos (0) entfällt."""
    pairs = []
    for _nr, _beg, home_pos, away_pos in template:
        if home_pos == 0 or away_pos == 0:
            continue
        pairs.append((order[home_pos - 1], order[away_pos - 1]))
    return pairs


def simulate_season(data: SimInput, runs: int = SIM_LAEUFE, seed: int = 0) -> SimulationResult:
    """Platzwahrscheinlichkeiten (Prozent) je Mannschaft aus ``runs`` simulierten Restsaisons.

    Deterministisch für einen Seed. Ohne Resttage ist das Ergebnis die aktuelle Tabelle (100 %).
    Mit weniger als ``SIM_MIN_SAETZE`` Sätzen einer Mannschaft ist ``enough_data`` falsch.
    """
    ids = [t.id for t in data.teams]
    n = len(ids)
    result = SimulationResult(runs=runs, seed=seed, enough_data=True)

    def fill(counts: dict[int, list[float]]):
        for tid in ids:
            probs = counts[tid]
            result.place_probabilities[tid] = probs
            result.expected_place[tid] = sum((place + 1) * p for place, p in enumerate(probs)) / 100
            result.promotion_probability[tid] = sum(probs[:data.promotion_places])
            result.relegation_probability[tid] = (
                sum(probs[n - data.relegation_places:]) if data.relegation_places else 0.0
            )

    if not data.remaining_days:  # Saison entschieden: echte Tabelle, 100 %
        order = data.current_order or sorted(ids)
        fill({tid: [100.0 if order.index(tid) == place else 0.0 for place in range(n)] for tid in ids})
        return result

    if any(t.set_count < SIM_MIN_SAETZE for t in data.teams):
        result.enough_data = False
        return result
    if any(max(row[2], row[3]) > n for row in data.template):
        raise SimulationError('Spielplan-Template verweist auf mehr Positionen als Mannschaften')

    index = {tid: i for i, tid in enumerate(ids)}
    tables = _pair_tables(data.teams)
    rng = random.Random(seed)
    counts = {tid: [0] * n for tid in ids}
    by_start = sorted(ids, key=lambda tid: (data.teams[index[tid]].start_position or 999, tid))
    no_stern: set = set()

    for _ in range(runs):
        stats = {
            t.id: {'mp': t.match_points, 'sp_net': t.set_points_net, 'startposition': t.start_position}
            for t in data.teams
        }
        h2h = dict(data.head_to_head)
        cmp = _tabellen_vergleich(stats, no_stern, h2h)
        key = functools.cmp_to_key(cmp)

        for _day in data.remaining_days:
            if any(s['mp'] > 0 for s in stats.values()):
                order = sorted(ids, key=key)
            else:  # noch kein Matchpunkt: Startposition (wie _get_ranked_mannschaften)
                order = by_start
            for home, away in _pairings(order, data.template):
                cum, outcomes = tables[(index[home], index[away])]
                pick = min(bisect_left(cum, rng.random() * cum[-1]), len(outcomes) - 1)
                mp_h, mp_a, diff = outcomes[pick]
                stats[home]['mp'] += mp_h
                stats[away]['mp'] += mp_a
                stats[home]['sp_net'] += diff
                stats[away]['sp_net'] -= diff
                prev = h2h.get((home, away), (0, 0))
                h2h[(home, away)] = (prev[0] + mp_h, prev[1] + mp_a)
                h2h[(away, home)] = (prev[1] + mp_a, prev[0] + mp_h)

        for place, tid in enumerate(sorted(ids, key=key)):
            counts[tid][place] += 1

    fill({tid: [c * 100.0 / runs for c in counts[tid]] for tid in ids})
    return result


def load_simulation_input(veranstaltung: Veranstaltung) -> SimInput:
    """Einziger ORM-Zugriff: lädt Tabellenstand, Satzstatistik, Resttage und Template (konstante
    Anzahl Abfragen, unabhängig von der Datenmenge)."""
    if veranstaltung.liga.modus != Liga.Modus.SATZSYSTEM:
        raise SimulationError('Der Saison-Simulator unterstützt nur Satzsystem-Ligen')
    template = (
        [tuple(r) for r in veranstaltung.custom_spielplan]
        if veranstaltung.custom_spielplan is not None
        else _SPIELPLAENE.get(veranstaltung.groesse)
    )
    if not template:
        raise SimulationError(f'Kein Spielplan für Ligagröße {veranstaltung.groesse}')

    daten = _lade_tabellen_daten(veranstaltung)
    mannschaften, stats, head_to_head, _vorteil = _tabellen_stats(daten)
    if len(mannschaften) != veranstaltung.groesse:
        raise SimulationError('Anzahl Mannschaften stimmt nicht mit der Ligagröße überein')
    current_order = [row['mannschaft_id'] for row in _berechne_tabelle(daten)]

    sums = team_set_sums([m.id for m in mannschaften])
    teams = []
    for m in mannschaften:
        values = sums[m.id]
        teams.append(SimTeam(
            id=m.id,
            set_mean=statistics.fmean(values) if values else 0.0,
            set_std=statistics.pstdev(values) if len(values) > 1 else 0.0,
            set_count=len(values),
            match_points=stats[m.id]['mp'],
            set_points_net=stats[m.id]['sp_net'],
            start_position=m.startposition,
        ))

    played = {match.wettkampftag.tag for match in daten.matches}
    remaining = sorted(
        tag for tag in Wettkampftag.objects.filter(veranstaltung=veranstaltung).values_list('tag', flat=True)
        if tag not in played
    )
    return SimInput(
        teams=teams, remaining_days=remaining, template=template,
        head_to_head=dict(head_to_head), current_order=current_order,
        promotion_places=veranstaltung.aufstiegsplaetze,
        relegation_places=veranstaltung.abstiegsplaetze,
        last_played_day=max(played) if played else None,
    )


def simulation_seed(veranstaltung: Veranstaltung, data: SimInput) -> int:
    """Deterministischer Seed aus Veranstaltung und Datenstand (gleicher Stand → gleiches Ergebnis)."""
    state = (
        veranstaltung.id,
        tuple((t.id, t.set_count, t.match_points, t.set_points_net) for t in data.teams),
        tuple(data.remaining_days),
    )
    return zlib.crc32(repr(state).encode())


def simulate_veranstaltung(veranstaltung: Veranstaltung, runs: int = SIM_LAEUFE) -> SimulationResult:
    data = load_simulation_input(veranstaltung)
    return simulate_season(data, runs=runs, seed=simulation_seed(veranstaltung, data))


logger = logging.getLogger(__name__)


def berechne_saison_simulation(veranstaltung_id: int) -> SaisonSimulation | None:
    """Fachlogik des Huey-Jobs (Issue #196): rechnet und speichert die Saison-Prognose.

    * Veranstaltung weg, nicht in Phase Laufend oder K.-o.-Liga → gespeicherte Zeile löschen.
    * Zu wenig Daten → Zeile mit ``{"reason": "not_enough_data"}`` (kein Ergebnis).
    * Sonst Ergebnis speichern (Prozentwerte auf 1 Nachkommastelle).
    """
    v = Veranstaltung.objects.select_related('liga').filter(id=veranstaltung_id).first()
    if v is None:
        return None
    if v.phase != Veranstaltung.Phase.LAUFEND or v.liga.modus != Liga.Modus.SATZSYSTEM:
        SaisonSimulation.objects.filter(veranstaltung_id=veranstaltung_id).delete()
        return None
    try:
        data = load_simulation_input(v)
    except SimulationError as exc:
        logger.info('Saison-Simulation für Veranstaltung %s nicht möglich: %s', veranstaltung_id, exc)
        SaisonSimulation.objects.filter(veranstaltung_id=veranstaltung_id).delete()
        return None

    result = simulate_season(data, runs=SIM_LAEUFE, seed=simulation_seed(v, data))
    if not result.enough_data:
        ergebnis = {'reason': 'not_enough_data'}
    else:
        place = {tid: i for i, tid in enumerate(data.current_order, 1)}
        ergebnis = {
            'promotion_places': data.promotion_places,
            'relegation_places': data.relegation_places,
            'teams': [
                {
                    'team_id': t.id,
                    'current_place': place.get(t.id),
                    'place_probabilities': [round(p, 1) for p in result.place_probabilities[t.id]],
                    'champion': round(result.place_probabilities[t.id][0], 1),
                    'expected_place': round(result.expected_place[t.id], 1),
                    'promotion_probability': round(result.promotion_probability[t.id], 1),
                    'relegation_probability': round(result.relegation_probability[t.id], 1),
                }
                for t in data.teams
            ],
        }
    row, _ = SaisonSimulation.objects.update_or_create(
        veranstaltung=v,
        defaults={
            'berechnet_am': timezone.now(),
            'datenstand_tag': data.last_played_day,
            'anzahl_laeufe': result.runs if result.enough_data else 0,
            'ergebnis': ergebnis,
        },
    )
    return row
