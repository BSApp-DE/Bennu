"""Tests für `GET /api/public/matches/{match_id}/satzchance` (Issue #193)."""
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext

from tests_base import BaseAPITestCase

from wettkampf.models import Liga, Mannschaftsmitglied, Match, Passe, Veranstaltung

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT


class SatzchanceTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.ev = self.make_veranstaltung(liga=self.make_liga(modus=Liga.Modus.SATZSYSTEM), phase=LAUFEND)
        self.day = self.make_wettkampftag(self.ev)
        self.history_day = self.make_wettkampftag(self.ev, tag=2)
        self.hist_nr = 100
        self.home_team, self.home_mm = self.make_team('Heim', 1)
        self.away_team, self.away_mm = self.make_team('Gast', 2)
        self.home = Match.objects.create(wettkampftag=self.day, nr=1, begegnung=1,
                                         mannschaft=self.home_team, scheibennummer=1)
        self.away = Match.objects.create(wettkampftag=self.day, nr=1, begegnung=1,
                                         mannschaft=self.away_team, scheibennummer=2)

    def make_team(self, name, nummer):
        team = self.make_mannschaft(
            self.make_verein(name=name, identifier=f'{name.lower()}{self.ev.id}'),
            self.ev, nummer=nummer,
        )
        mms = [
            Mannschaftsmitglied.objects.create(mannschaft=team, vereinsmitglied=self.make_mitglied(team.verein))
            for _ in range(3)
        ]
        return team, mms

    def history(self, team, mms, ring, passes=15):
        """`passes` × 2 published arrows of value `ring` per shooter (≥ 30 arrows → individual)."""
        self.hist_nr += 1
        m = Match.objects.create(wettkampftag=self.history_day, nr=self.hist_nr, begegnung=1,
                                 mannschaft=team, scheibennummer=1)
        for mm in mms:
            for lfd in range(1, passes + 1):
                Passe.objects.create(match=m, mannschaftsmitglied=mm, lfd_nr=lfd,
                                     ringzahl_pfeil1=ring, ringzahl_pfeil2=ring)

    def shoot(self, match, mms, satz, arrows):
        """arrows: je Schütze (a1, a2); None = Passe noch nicht erfasst."""
        for mm, pair in zip(mms, arrows):
            if pair is not None:
                Passe.objects.create(match=match, mannschaftsmitglied=mm, lfd_nr=satz,
                                     ringzahl_pfeil1=pair[0], ringzahl_pfeil2=pair[1])

    def get(self, match=None, status=200):
        r = self.client.get(f'/api/public/matches/{(match or self.home).id}/satzchance')
        self.assertEqual(r.status_code, status, r.content)
        return r.json()

    def prepare_one_arrow_missing(self, home_penalty=0):
        self.history(self.home_team, self.home_mm, 10)
        self.history(self.away_team, self.away_mm, 10)
        self.shoot(self.home, self.home_mm, 1, [(10, 10), (10, 10), (10, 10)])
        self.shoot(self.away, self.away_mm, 1, [(10, 10), (10, 10), (10, None)])
        Passe.objects.filter(match=self.away, lfd_nr=1, ringzahl_pfeil2=None).update(ringzahl_pfeil2=None)
        if home_penalty:
            self.home.strafpunkte_satz1 = home_penalty
            self.home.save()

    def test_one_arrow_missing_is_deterministic(self):
        self.prepare_one_arrow_missing()
        d = self.get()
        self.assertTrue(d['running'])
        self.assertEqual(d['set_number'], 1)
        self.assertEqual(d['home'], {'total': 60, 'remaining_arrows': 0})
        self.assertEqual(d['away'], {'total': 50, 'remaining_arrows': 1})
        # missing arrow is a 10 for sure (individual distribution) → 60:60 → 1:1
        self.assertEqual(d['chances'], {'home_win': 0.0, 'draw': 100.0, 'away_win': 0.0})
        self.assertEqual(d['data_basis'], 'shooters')

    def test_penalty_points_are_respected(self):
        self.prepare_one_arrow_missing(home_penalty=3)
        d = self.get()
        self.assertEqual(d['home']['total'], 57)
        self.assertEqual(d['chances'], {'home_win': 0.0, 'draw': 0.0, 'away_win': 100.0})

    def test_partner_match_gives_same_result(self):
        self.prepare_one_arrow_missing()
        self.assertEqual(self.get(self.home)['home'], self.get(self.away)['home'])

    def test_half_entered_set_with_unknown_shooters_uses_pool(self):
        self.history(self.home_team, self.home_mm, 10)
        self.history(self.away_team, self.away_mm, 8)
        self.shoot(self.home, self.home_mm, 1, [(10, None), None, None])
        self.shoot(self.away, self.away_mm, 1, [(8, 8), None, None])
        d = self.get()
        self.assertTrue(d['running'])
        self.assertEqual(d['home'], {'total': 10, 'remaining_arrows': 5})
        self.assertEqual(d['away'], {'total': 16, 'remaining_arrows': 4})
        self.assertEqual(d['data_basis'], 'mixed')
        c = d['chances']
        self.assertAlmostEqual(c['home_win'] + c['draw'] + c['away_win'], 100.0, places=1)
        self.assertGreater(c['home_win'], c['away_win'])

    def test_shooter_with_few_arrows_falls_back_to_pool(self):
        self.history(self.home_team, self.home_mm, 10, passes=5)  # 10 arrows each → pooled
        self.history(self.away_team, self.away_mm, 10, passes=5)
        self.shoot(self.home, self.home_mm, 1, [(10, 10), (10, 10), (10, None)])
        self.shoot(self.away, self.away_mm, 1, [(5, 5), (5, 5), (5, 5)])
        d = self.get()
        self.assertEqual(d['data_basis'], 'season')
        self.assertEqual(d['chances'], {'home_win': 100.0, 'draw': 0.0, 'away_win': 0.0})

    def test_finished_encounter_has_no_chances(self):
        self.history(self.home_team, self.home_mm, 10)
        for satz in (1, 2, 3):  # home wins three sets → 6 set points
            self.shoot(self.home, self.home_mm, satz, [(10, 10)] * 3)
            self.shoot(self.away, self.away_mm, satz, [(5, 5)] * 3)
        self.shoot(self.home, self.home_mm, 4, [(10, 10), None, None])
        d = self.get()
        self.assertFalse(d['running'])
        self.assertIsNone(d['chances'])
        self.assertIsNone(d['set_number'])

    def test_not_started_encounter_is_not_running(self):
        d = self.get()
        self.assertFalse(d['running'])
        self.assertIsNone(d['chances'])

    def test_next_set_after_completed_set_is_estimated(self):
        """Sets are recorded as a whole: after set 1 the estimate covers the whole set 2."""
        self.history(self.home_team, self.home_mm, 10)
        self.history(self.away_team, self.away_mm, 8)
        self.shoot(self.home, self.home_mm, 1, [(10, 10)] * 3)
        self.shoot(self.away, self.away_mm, 1, [(5, 5)] * 3)
        for mm in self.home_mm:  # empty Passen of the later sets, as the Schusszettel creates them
            Passe.objects.create(match=self.home, mannschaftsmitglied=mm, lfd_nr=2)
        d = self.get()
        self.assertTrue(d['running'])
        self.assertEqual(d['set_number'], 2)
        self.assertEqual(d['home'], {'total': 0, 'remaining_arrows': 6})
        self.assertEqual(d['away'], {'total': 0, 'remaining_arrows': 6})
        # home shoots only 10s (60), away only 8s (48) → home wins the set for sure
        self.assertEqual(d['chances'], {'home_win': 100.0, 'draw': 0.0, 'away_win': 0.0})

    def test_result_is_cached_for_all_viewers(self):
        self.prepare_one_arrow_missing()
        first = self.get()
        with self.assertNumQueries(0):
            self.assertEqual(self.get(), first)

    def test_query_count_is_independent_of_data_volume(self):
        self.prepare_one_arrow_missing()
        with CaptureQueriesContext(connection) as small:
            self.get()
        for _ in range(5):
            self.history(self.home_team, self.home_mm, 9)
            self.history(self.away_team, self.away_mm, 9)
        cache.clear()
        with CaptureQueriesContext(connection) as large:
            self.get()
        self.assertEqual(len(small), len(large))
        self.assertLessEqual(len(large), 10)

    def test_unknown_match_is_404(self):
        r = self.client.get('/api/public/matches/999999/satzchance')
        self.assertEqual(r.status_code, 404)

    def test_planned_event_is_404(self):
        self.ev.phase = GEPLANT
        self.ev.save()
        self.get(status=404)

    def test_no_data_at_all_gives_no_chances(self):
        self.shoot(self.home, self.home_mm, 1, [(10, None), None, None])
        d = self.get()
        self.assertTrue(d['running'])
        self.assertIsNone(d['chances'])
