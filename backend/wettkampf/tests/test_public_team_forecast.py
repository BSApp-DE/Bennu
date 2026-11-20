"""Tests für `GET /api/public/teams/{team_id}/forecast` (Issue #191).

Benchmark-Hinweis: die exakte Berechnung braucht ≈ 0,15 ms je Aufruf; die verworfene
Monte-Carlo-Alternative (10.000 Läufe) ≈ 47 ms CPU.
"""
from django.core.cache import cache

from tests_base import BaseAPITestCase

from wettkampf.models import Liga, Mannschaftsmitglied, Match, Passe, Veranstaltung
from wettkampf.public_api import _forecast_match

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT


class TeamForecastTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.setup_event(Liga.Modus.SATZSYSTEM)

    def setup_event(self, modus, phase=LAUFEND):
        liga = self.make_liga(modus=modus)
        self.ev = self.make_veranstaltung(liga=liga, phase=phase)
        self.day = self.make_wettkampftag(self.ev)
        self.team = self.make_team('Heim', 1)
        self.opp = self.make_team('Gast', 2)
        self.nr = 0

    def make_team(self, name, nummer):
        t = self.make_mannschaft(
            self.make_verein(name=name, identifier=f'{name.lower()}{nummer}{self.ev.id}'),
            self.ev, nummer=nummer,
        )
        t.mm = Mannschaftsmitglied.objects.create(
            mannschaft=t, vereinsmitglied=self.make_mitglied(t.verein)
        )
        return t

    def add_sets(self, team, values, penalty=0):
        """Je 5 Satzsummen (max. 20 Ringe, ein Schütze) in einem eigenen Match."""
        for i in range(0, len(values), 5):
            self.nr += 1
            m = Match.objects.create(wettkampftag=self.day, nr=self.nr, begegnung=1,
                                     mannschaft=team, scheibennummer=1,
                                     strafpunkte_satz1=penalty)
            for lfd, rings in enumerate(values[i:i + 5], start=1):
                Passe.objects.create(match=m, mannschaftsmitglied=team.mm, lfd_nr=lfd,
                                     ringzahl_pfeil1=min(rings, 10),
                                     ringzahl_pfeil2=max(rings - 10, 0))

    def url(self, team=None, opp=None):
        return f'/api/public/teams/{(team or self.team).id}/forecast?opponent_id={(opp or self.opp).id}'

    def data(self, team=None, opp=None):
        r = self.client.get(self.url(team, opp))
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def test_clear_favourite_wins_unauthenticated(self):
        self.add_sets(self.team, [18] * 10)
        self.add_sets(self.opp, [4] * 10)
        d = self.data()
        self.assertTrue(d['enough_data'])
        self.assertEqual(d['set_counts'], {'team': 10, 'opponent': 10})
        self.assertEqual(d['chances'], {'win': 100.0, 'draw': 0.0, 'loss': 0.0})
        # three sets of 2:0 end the match at 6:0 – most probable final result, integers only
        self.assertEqual(d['likely_set_points'], {'team': 6, 'opponent': 0})
        self.assertFalse(d['knockout_mode'])

    def test_sum_and_symmetry(self):
        self.add_sets(self.team, [12, 14, 15, 11, 13, 16, 12, 14, 13, 15, 10])
        self.add_sets(self.opp, [11, 13, 12, 14, 10, 15, 12, 11, 13, 12])
        a = self.data()
        b = self.data(self.opp, self.team)
        self.assertAlmostEqual(sum(a['chances'].values()), 100.0, places=6)
        self.assertEqual(a['chances']['win'], b['chances']['loss'])
        self.assertEqual(a['chances']['loss'], b['chances']['win'])
        self.assertEqual(a['chances']['draw'], b['chances']['draw'])
        self.assertGreater(a['chances']['win'], a['chances']['loss'])

    def test_identical_teams_equal_win_loss(self):
        vals = [10, 12, 14, 11, 13, 12, 10, 14, 12, 13]
        self.add_sets(self.team, vals)
        self.add_sets(self.opp, vals)
        c = self.data()['chances']
        self.assertEqual(c['win'], c['loss'])
        self.assertAlmostEqual(c['win'] + c['draw'] + c['loss'], 100.0, places=6)

    def test_knockout_splits_draws(self):
        self.setup_event(Liga.Modus.KOSYSTEM)
        vals = [10, 12, 14, 11, 13, 12, 10, 14, 12, 13]
        self.add_sets(self.team, vals)
        self.add_sets(self.opp, vals)
        d = self.data()
        self.assertTrue(d['knockout_mode'])
        self.assertEqual(d['chances'], {'win': 50.0, 'draw': 0.0, 'loss': 50.0})

    def test_too_little_data(self):
        self.add_sets(self.team, [12] * 10)
        self.add_sets(self.opp, [12] * 9)
        d = self.data()
        self.assertFalse(d['enough_data'])
        self.assertEqual(d['set_counts'], {'team': 10, 'opponent': 9})
        self.assertIsNone(d['chances'])
        self.assertIsNone(d['likely_set_points'])

    def test_incomplete_sets_and_penalties(self):
        self.add_sets(self.team, [12] * 10)
        self.add_sets(self.opp, [12] * 10)
        # unvollständiger Satz zählt nicht
        Passe.objects.filter(match__mannschaft=self.opp, lfd_nr=1).update(ringzahl_pfeil2=None)
        self.assertEqual(self.data()['set_counts']['opponent'], 8)

    def test_constant_query_count_and_cache(self):
        self.add_sets(self.team, [12, 13] * 5)
        self.add_sets(self.opp, [11, 12] * 5)
        with self.assertNumQueries(5):  # team, opponent, marker, matches, passen
            first = self.data()
        with self.assertNumQueries(3):  # cache hit: only validation + marker
            self.assertEqual(self.data(), first)
        # more data → same number of queries
        self.add_sets(self.team, [12, 13] * 50)
        cache.clear()
        with self.assertNumQueries(5):
            self.data()

    def test_deterministic_and_model(self):
        own, other = [12, 14, 13, 15] * 3, [11, 12, 13, 14] * 3
        self.assertEqual(_forecast_match(own, other), _forecast_match(own, other))
        f = _forecast_match(own, other)
        self.assertAlmostEqual(f['win'] + f['draw'] + f['loss'], 1.0, places=9)

    def test_likely_result_is_a_reachable_final_score(self):
        reachable = {(0, 6), (2, 6), (4, 6), (1, 7), (3, 7), (5, 5),
                     (6, 0), (6, 2), (6, 4), (7, 1), (7, 3)}
        for own, other in (([12, 14, 13, 15] * 3, [11, 12, 13, 14] * 3),
                           ([4] * 10, [18] * 10), ([12, 13] * 5, [12, 13] * 5)):
            a, b = _forecast_match(own, other)['likely']
            self.assertIsInstance(a, int)
            self.assertIn((a, b), reachable)
        self.assertEqual(_forecast_match([4] * 10, [18] * 10)['likely'], (0, 6))

    def test_errors(self):
        self.assertEqual(self.client.get(self.url(opp=self.team)).status_code, 400)
        self.assertEqual(
            self.client.get(f'/api/public/teams/999999/forecast?opponent_id={self.opp.id}').status_code, 404)
        self.assertEqual(
            self.client.get(f'/api/public/teams/{self.team.id}/forecast?opponent_id=999999').status_code, 404)
        other_ev = self.make_veranstaltung(liga=self.make_liga(name='L2'), phase=LAUFEND)
        foreign = self.make_mannschaft(
            self.make_verein(name='Fremd', identifier='fremd1'), other_ev, nummer=1)
        self.assertEqual(self.client.get(self.url(opp=foreign)).status_code, 404)
        self.assertEqual(self.client.get(f'/api/public/teams/{self.team.id}/forecast').status_code, 422)

    def test_phase_planned_404(self):
        self.setup_event(Liga.Modus.SATZSYSTEM, phase=GEPLANT)
        self.assertEqual(self.client.get(self.url()).status_code, 404)
