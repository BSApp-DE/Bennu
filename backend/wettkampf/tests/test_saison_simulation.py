"""Tests für den Saison-Simulator (Issue #195).

Benchmark (Entwicklungsrechner): 8 Mannschaften, 7 Resttage (Einfachrunde, 28 Begegnungen je Tag),
2000 Läufe ≈ 0,4 s CPU; Obergrenze im Test großzügig, damit er auf CI-Rechnern stabil bleibt.
"""
import time

from django.db import connection
from django.test.utils import CaptureQueriesContext

from tests_base import BaseAPITestCase

from wettkampf.api._constants import _SPIELPLAENE
from wettkampf.models import Liga, Mannschaftsmitglied, Match, Passe, Veranstaltung
from wettkampf.saison_simulation import (
    SIM_LAEUFE, SimInput, SimTeam, SimulationError, _pairings, load_simulation_input,
    simulate_season, simulate_veranstaltung,
)

TEMPLATE_4 = [tuple(r) for r in _SPIELPLAENE[4]]
TEMPLATE_8 = [tuple(r) for r in _SPIELPLAENE[8]]


def teams(n, mean=40.0, std=4.0, **over):
    return [SimTeam(i, mean, std, 20, 0, 0, i, **over) for i in range(1, n + 1)]


def data(n=4, days=(1, 2), template=TEMPLATE_4, **kw):
    return SimInput(teams=kw.pop('team_list', None) or teams(n), remaining_days=list(days),
                    template=template, **kw)


class SimulationCoreTests(BaseAPITestCase):
    def test_probabilities_sum_to_100_per_team_and_place(self):
        r = simulate_season(data(), runs=500, seed=1)
        for probs in r.place_probabilities.values():
            self.assertAlmostEqual(sum(probs), 100.0, places=6)
        for place in range(4):
            self.assertAlmostEqual(sum(p[place] for p in r.place_probabilities.values()), 100.0, places=6)

    def test_deterministic_for_seed(self):
        a = simulate_season(data(), runs=300, seed=7)
        b = simulate_season(data(), runs=300, seed=7)
        c = simulate_season(data(), runs=300, seed=8)
        self.assertEqual(a.place_probabilities, b.place_probabilities)
        self.assertNotEqual(a.place_probabilities, c.place_probabilities)

    def test_no_remaining_days_equals_current_table(self):
        r = simulate_season(data(days=(), current_order=[3, 1, 4, 2], promotion_places=1,
                                 relegation_places=2), seed=1)
        self.assertEqual(r.place_probabilities[3], [100.0, 0.0, 0.0, 0.0])
        self.assertEqual(r.place_probabilities[2], [0.0, 0.0, 0.0, 100.0])
        self.assertEqual(r.expected_place[4], 3.0)
        self.assertEqual(r.promotion_probability[3], 100.0)
        self.assertEqual(r.relegation_probability[2], 100.0)
        self.assertEqual(r.relegation_probability[4], 100.0)
        self.assertEqual(r.relegation_probability[1], 0.0)

    def test_too_little_data(self):
        t = teams(4)
        t[2] = SimTeam(3, 40.0, 4.0, 9, 0, 0, 3)
        r = simulate_season(data(team_list=t), runs=50, seed=1)
        self.assertFalse(r.enough_data)
        self.assertEqual(r.place_probabilities, {})

    def test_dominant_team_wins_the_title(self):
        t = teams(4)
        t[0] = SimTeam(1, 52.0, 2.0, 20, 0, 0, 1)
        r = simulate_season(data(team_list=t), runs=1000, seed=3)
        self.assertGreater(r.place_probabilities[1][0], 90.0)
        self.assertLess(r.expected_place[1], 1.2)

    def test_identical_teams_are_roughly_equal(self):
        r = simulate_season(data(days=(1, 2, 3)), runs=SIM_LAEUFE, seed=42)
        for probs in r.place_probabilities.values():
            for p in probs:
                self.assertAlmostEqual(p, 25.0, delta=6.0)

    def test_promotion_and_relegation_probability(self):
        t = teams(4)
        t[0] = SimTeam(1, 52.0, 2.0, 20, 0, 0, 1)
        r = simulate_season(data(team_list=t, promotion_places=1, relegation_places=1), runs=500, seed=3)
        self.assertEqual(r.promotion_probability[1], r.place_probabilities[1][0])
        self.assertAlmostEqual(
            sum(r.relegation_probability.values()), 100.0, places=6)  # genau 1 Absteiger je Lauf

    def test_tie_is_broken_by_start_position_then_head_to_head(self):
        bye = [(1, 1, 1, 0), (1, 2, 2, 0)]  # alle spielfrei → Stand bleibt unverändert (Gleichstand)
        two = [SimTeam(1, 40.0, 4.0, 20, 0, 0, 2), SimTeam(2, 40.0, 4.0, 20, 0, 0, 1)]
        r = simulate_season(SimInput(two, [1], bye), runs=50, seed=1)
        self.assertEqual(r.place_probabilities[2][0], 100.0)  # Startposition 1 vorn
        r = simulate_season(SimInput(two, [1], bye, head_to_head={(1, 2): (2, 0), (2, 1): (0, 2)}),
                            runs=50, seed=1)
        self.assertEqual(r.place_probabilities[1][0], 100.0)  # Direktvergleich schlägt Startposition

    def test_template_with_too_many_positions_is_rejected(self):
        with self.assertRaises(SimulationError):
            simulate_season(data(n=4, template=TEMPLATE_8), runs=10, seed=1)

    def test_benchmark_eight_teams(self):
        start = time.perf_counter()
        simulate_season(data(n=8, days=range(1, 8), template=TEMPLATE_8), runs=SIM_LAEUFE, seed=1)
        self.assertLess(time.perf_counter() - start, 15.0)


class PairingTests(BaseAPITestCase):
    def test_pairs_follow_template_positions(self):
        pairs = _pairings([10, 20, 30, 40], TEMPLATE_4)
        self.assertEqual(pairs[:2], [(10, 40), (20, 30)])  # (1,1,1,4), (1,2,2,3)
        self.assertEqual(len(pairs), 12)

    def test_custom_template_and_bye(self):
        custom = [(1, 1, 3, 1), (1, 2, 0, 2), (2, 1, 4, 0)]
        self.assertEqual(_pairings([10, 20, 30, 40], custom), [(30, 10)])  # Freilos entfällt


class LoaderTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.liga = self.make_liga(modus=Liga.Modus.SATZSYSTEM)
        self.ev = self.make_veranstaltung(liga=self.liga, phase=Veranstaltung.Phase.LAUFEND)
        self.ev.groesse = 4
        self.ev.aufstiegsplaetze, self.ev.abstiegsplaetze = 1, 1
        self.ev.save()
        self.day1 = self.make_wettkampftag(self.ev, tag=1)
        self.day2 = self.make_wettkampftag(self.ev, tag=2)
        self.teams = []
        for i in range(1, 5):
            t = self.make_mannschaft(
                self.make_verein(name=f'V{i}', identifier=f'v{i}'), self.ev, nummer=1)
            t.startposition = i
            t.save()
            t.mm = Mannschaftsmitglied.objects.create(
                mannschaft=t, vereinsmitglied=self.make_mitglied(t.verein))
            self.teams.append(t)
        self.nr = 0

    def add_sets(self, team, count, rings=40):
        for _ in range(count):
            self.nr += 1
            m = Match.objects.create(wettkampftag=self.day1, nr=100 + self.nr, begegnung=1,
                                     mannschaft=team, scheibennummer=1)
            Passe.objects.create(match=m, mannschaftsmitglied=team.mm, lfd_nr=1,
                                 ringzahl_pfeil1=min(rings, 10), ringzahl_pfeil2=max(rings - 10, 0))

    def score_first_match(self):
        a = Match.objects.create(wettkampftag=self.day1, nr=1, begegnung=1, mannschaft=self.teams[0],
                                 scheibennummer=1, matchpunkte=2, satzpunkte=6)
        Match.objects.create(wettkampftag=self.day1, nr=1, begegnung=1, mannschaft=self.teams[1],
                             scheibennummer=2, matchpunkte=0, satzpunkte=2)
        return a

    def test_knockout_league_is_rejected(self):
        ko = self.make_liga(name='KO', modus=Liga.Modus.KOSYSTEM)
        ev = self.make_veranstaltung(liga=ko, phase=Veranstaltung.Phase.LAUFEND)
        with self.assertRaises(SimulationError):
            simulate_veranstaltung(ev)

    def test_loads_table_remaining_days_and_places(self):
        self.score_first_match()
        for t in self.teams:
            self.add_sets(t, 12)
        d = load_simulation_input(self.ev)
        self.assertEqual(d.remaining_days, [2])
        self.assertEqual(d.current_order[0], self.teams[0].id)
        by_id = {t.id: t for t in d.teams}
        self.assertEqual(by_id[self.teams[0].id].match_points, 2)
        self.assertEqual(by_id[self.teams[0].id].set_points_net, 4)
        self.assertEqual(by_id[self.teams[0].id].set_count, 12 + 0)
        self.assertEqual((d.promotion_places, d.relegation_places), (1, 1))
        self.assertEqual(d.template, TEMPLATE_4)
        r = simulate_veranstaltung(self.ev, runs=300)
        self.assertTrue(r.enough_data)
        for probs in r.place_probabilities.values():
            self.assertAlmostEqual(sum(probs), 100.0, places=6)
        self.assertEqual(r.seed, simulate_veranstaltung(self.ev, runs=300).seed)

    def test_too_little_data_from_db(self):
        self.score_first_match()
        for t in self.teams:
            self.add_sets(t, 3)
        self.assertFalse(simulate_veranstaltung(self.ev, runs=50).enough_data)

    def test_custom_template_is_used(self):
        self.ev.custom_spielplan = [[1, 1, 1, 2], [1, 2, 3, 4]]
        self.ev.save()
        self.assertEqual(load_simulation_input(self.ev).template, [(1, 1, 1, 2), (1, 2, 3, 4)])

    def test_query_count_is_constant(self):
        self.score_first_match()
        for t in self.teams:
            self.add_sets(t, 12)
        with CaptureQueriesContext(connection) as small:
            load_simulation_input(self.ev)
        for t in self.teams:
            self.add_sets(t, 30)
        with CaptureQueriesContext(connection) as large:
            load_simulation_input(self.ev)
        self.assertEqual(len(small), len(large))
        self.assertLessEqual(len(large), 12)
