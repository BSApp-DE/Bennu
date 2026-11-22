"""Tests für `GET /api/public/shooters/{member_id}/consistency` (Issue #171)."""
from unittest.mock import patch

from tests_base import BaseAPITestCase

from wettkampf.models import Mannschaftsmitglied, Match, Passe, Veranstaltung

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT


class ConsistencyTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.verein = self.make_verein()
        self.member = self.make_mitglied(self.verein)

    def _passen(self, phase=LAUFEND, sportjahr=2025, values=((10, 9),)):
        ev = self.make_veranstaltung(name=f'V{sportjahr}{phase}', sportjahr=sportjahr, phase=phase)
        day = self.make_wettkampftag(ev)
        team = self.make_mannschaft(self.verein, ev, sportjahr=sportjahr)
        mm = Mannschaftsmitglied.objects.create(mannschaft=team, vereinsmitglied=self.member)
        match = Match.objects.create(wettkampftag=day, nr=1, begegnung=1, mannschaft=team, scheibennummer=1)
        for i, (a, b) in enumerate(values, start=1):
            Passe.objects.create(match=match, mannschaftsmitglied=mm, lfd_nr=i,
                                 ringzahl_pfeil1=a, ringzahl_pfeil2=b)
        return ev

    def url(self, member_id=None, event_id=None):
        u = f'/api/public/shooters/{member_id or self.member.id}/consistency'
        return u + (f'?event_id={event_id}' if event_id is not None else '')

    def test_happy_path_unauthenticated(self):
        ev = self._passen(values=[(10, 10), (5, 5)] * 5)  # sums 20/10, mean 15, pstdev 5
        r = self.client.get(self.url(event_id=ev.id))
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d['event_id'], ev.id)
        self.assertEqual(d['pass_count'], 10)
        self.assertTrue(d['enough_data'])
        self.assertEqual(d['set'], {'average': 15.0, 'std_dev': 5.0, 'min': 10, 'max': 20, 'median': 15})
        self.assertEqual(d['arrow']['average'], 7.5)
        self.assertEqual(d['arrow']['std_dev'], 2.5)
        self.assertEqual(d['variation_coefficient'], 33.3)
        self.assertEqual(d['rating'], 'fluctuating')

    def _rating_for_cv(self, cv):
        from wettkampf import public_api
        # Patch pstdev so the coefficient is exact: mean 10 → std = cv/10.
        self._passen(values=[(5, 5)] * 10)
        with patch('statistics.pstdev', side_effect=[cv / 10, 0]):
            d = self.client.get(self.url()).json()
        return d['rating'], public_api

    def test_thresholds_boundaries(self):
        self.assertEqual(self._rating_for_cv(19.9)[0], 'very_consistent')
        Passe.objects.all().delete()
        self.assertEqual(self._rating_for_cv(20.0)[0], 'consistent')
        Passe.objects.all().delete()
        self.assertEqual(self._rating_for_cv(29.9)[0], 'consistent')
        Passe.objects.all().delete()
        self.assertEqual(self._rating_for_cv(30.0)[0], 'fluctuating')

    def test_very_consistent_real_data(self):
        self._passen(values=[(10, 9)] * 10)
        d = self.client.get(self.url()).json()
        self.assertEqual(d['set']['std_dev'], 0.0)
        self.assertEqual(d['variation_coefficient'], 0.0)
        self.assertEqual(d['rating'], 'very_consistent')

    def test_fewer_than_10_passes(self):
        self._passen(values=[(10, 9)] * 9)
        d = self.client.get(self.url()).json()
        self.assertEqual(d['pass_count'], 9)
        self.assertFalse(d['enough_data'])
        self.assertIsNone(d['rating'])
        self.assertIsNotNone(d['set'])

    def test_empty_data(self):
        d = self.client.get(self.url()).json()
        self.assertEqual(d['pass_count'], 0)
        self.assertFalse(d['enough_data'])
        self.assertIsNone(d['set'])
        self.assertIsNone(d['arrow'])
        self.assertIsNone(d['variation_coefficient'])
        self.assertIsNone(d['rating'])

    def test_mean_zero_no_division_by_zero(self):
        self._passen(values=[(0, 0)] * 10)
        d = self.client.get(self.url()).json()
        self.assertEqual(d['set']['average'], 0.0)
        self.assertIsNone(d['variation_coefficient'])
        self.assertIsNone(d['rating'])

    def test_incomplete_passe_ignored(self):
        self._passen(values=[(10, 9), (8, None)])
        self.assertEqual(self.client.get(self.url()).json()['pass_count'], 1)

    def test_season_filter_vs_all(self):
        ev1 = self._passen(sportjahr=2025, values=[(10, 10)] * 2)
        self._passen(sportjahr=2024, values=[(5, 5)] * 3)
        self.assertEqual(self.client.get(self.url(event_id=ev1.id)).json()['pass_count'], 2)
        self.assertEqual(self.client.get(self.url()).json()['pass_count'], 5)

    def test_phase_1_excluded(self):
        ev = self._passen(phase=GEPLANT, values=[(10, 10)])
        self.assertEqual(self.client.get(self.url(event_id=ev.id)).status_code, 404)
        self.assertEqual(self.client.get(self.url()).json()['pass_count'], 0)

    def test_unknown_member_and_event_404(self):
        self.assertEqual(self.client.get(self.url(member_id=999999)).status_code, 404)
        self.assertEqual(self.client.get(self.url(event_id=999999)).status_code, 404)

    def test_member_without_scores_in_event_404(self):
        ev = self._passen(values=[(10, 10)])
        other = self.make_mitglied(self.verein, vorname='Eva', nachname='Muster')
        self.assertEqual(self.client.get(self.url(member_id=other.id, event_id=ev.id)).status_code, 404)
