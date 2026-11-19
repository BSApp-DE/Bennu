"""Tests für `GET /api/public/shooters/{member_id}/hit-distribution` (Issue #169)."""
from tests_base import BaseAPITestCase

from wettkampf.models import Mannschaftsmitglied, Match, Passe, Veranstaltung

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT


class HitDistributionTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.verein = self.make_verein()
        self.member = self.make_mitglied(self.verein)

    def _passen(self, phase=LAUFEND, sportjahr=2025, values=((10, 9),), member=None):
        ev = self.make_veranstaltung(name=f'V{sportjahr}{phase}', sportjahr=sportjahr, phase=phase)
        day = self.make_wettkampftag(ev)
        team = self.make_mannschaft(self.verein, ev, sportjahr=sportjahr)
        mm = Mannschaftsmitglied.objects.create(mannschaft=team, vereinsmitglied=member or self.member)
        match = Match.objects.create(wettkampftag=day, nr=1, begegnung=1, mannschaft=team, scheibennummer=1)
        for i, (a, b) in enumerate(values, start=1):
            Passe.objects.create(match=match, mannschaftsmitglied=mm, lfd_nr=i,
                                 ringzahl_pfeil1=a, ringzahl_pfeil2=b)
        return ev

    def url(self, member_id=None, event_id=None):
        u = f'/api/public/shooters/{member_id or self.member.id}/hit-distribution'
        return u + (f'?event_id={event_id}' if event_id is not None else '')

    def test_happy_path_unauthenticated(self):
        ev = self._passen(values=[(10, 9), (10, 0)])
        r = self.client.get(self.url(event_id=ev.id))
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d['event_id'], ev.id)
        self.assertEqual(d['arrow_count'], 4)
        self.assertEqual([b['ring'] for b in d['distribution']], list(range(11)))
        by = {b['ring']: b for b in d['distribution']}
        self.assertEqual(by[10]['count'], 2)
        self.assertEqual(by[10]['share'], 50.0)
        self.assertEqual(by[9]['share'], 25.0)
        self.assertEqual(by[0]['count'], 1)
        self.assertEqual(by[5]['count'], 0)
        self.assertEqual(sum(b['count'] for b in d['distribution']), 4)

    def test_share_rounded_one_decimal(self):
        ev = self._passen(values=[(10, 9), (8, None)])  # incomplete passe ignored
        ev2 = self._passen(sportjahr=2024, values=[(1, 2), (3, 4), (5, 6)])
        d = self.client.get(self.url()).json()
        self.assertEqual(d['arrow_count'], 8)
        self.assertIsNone(d['event_id'])
        self.assertEqual({b['ring']: b['share'] for b in d['distribution']}[1], 12.5)

    def test_season_filter_vs_all(self):
        ev1 = self._passen(sportjahr=2025, values=[(10, 10)])
        self._passen(sportjahr=2024, values=[(5, 5)])
        self.assertEqual(self.client.get(self.url(event_id=ev1.id)).json()['arrow_count'], 2)
        self.assertEqual(self.client.get(self.url()).json()['arrow_count'], 4)

    def test_phase_1_excluded(self):
        ev = self._passen(phase=GEPLANT, values=[(10, 10)])
        self.assertEqual(self.client.get(self.url(event_id=ev.id)).status_code, 404)
        d = self.client.get(self.url()).json()
        self.assertEqual(d['arrow_count'], 0)

    def test_empty_no_division_by_zero(self):
        d = self.client.get(self.url()).json()
        self.assertEqual(d['arrow_count'], 0)
        self.assertEqual(len(d['distribution']), 11)
        self.assertTrue(all(b['count'] == 0 and b['share'] == 0 for b in d['distribution']))

    def test_unknown_member_and_event_404(self):
        self.assertEqual(self.client.get(self.url(member_id=999999)).status_code, 404)
        self.assertEqual(self.client.get(self.url(event_id=999999)).status_code, 404)

    def test_member_without_scores_in_event_404(self):
        ev = self._passen(values=[(10, 10)])
        other = self.make_mitglied(self.verein, vorname='Eva', nachname='Muster')
        self.assertEqual(self.client.get(self.url(member_id=other.id, event_id=ev.id)).status_code, 404)

    def test_anonymised_member_ok(self):
        from django.utils import timezone
        ev = self._passen(values=[(7, 8)])
        self.member.vorname = 'Anonym'
        self.member.nachname = '[DSGVO-gelöscht]'
        self.member.dsgvo_geloescht_am = timezone.now()
        self.member.save()
        r = self.client.get(self.url(event_id=ev.id))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['arrow_count'], 2)
