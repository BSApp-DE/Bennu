"""Tests für `GET /api/public/shooters/{member_id}/set-progression` (Issue #183)."""
from tests_base import BaseAPITestCase

from wettkampf.models import Mannschaftsmitglied, Match, Passe, Veranstaltung

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT


class SetProgressionTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.verein = self.make_verein()
        self.member = self.make_mitglied(self.verein)

    def _match(self, values, phase=LAUFEND, sportjahr=2025, member=None):
        """values: Liste von (pfeil1, pfeil2) für Satz 1..n."""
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
        u = f'/api/public/shooters/{member_id or self.member.id}/set-progression'
        return u + (f'?event_id={event_id}' if event_id is not None else '')

    def test_all_five_sets_unauthenticated(self):
        ev = self._match([(10, 10), (9, 9), (8, 8), (7, 7), (6, 6)])
        r = self.client.get(self.url(event_id=ev.id))
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d['event_id'], ev.id)
        self.assertEqual([s['set_number'] for s in d['sets']], [1, 2, 3, 4, 5])
        self.assertEqual([s['pass_count'] for s in d['sets']], [1] * 5)
        self.assertEqual([s['average'] for s in d['sets']], [10.0, 9.0, 8.0, 7.0, 6.0])
        self.assertEqual(d['overall_average'], 8.0)

    def test_only_three_sets_played_still_five_entries(self):
        self._match([(10, 10), (8, 8), (6, 6)])
        d = self.client.get(self.url()).json()
        self.assertEqual(len(d['sets']), 5)
        self.assertEqual([s['pass_count'] for s in d['sets']], [1, 1, 1, 0, 0])
        self.assertEqual([s['average'] for s in d['sets']], [10.0, 8.0, 6.0, None, None])
        self.assertEqual(d['overall_average'], 8.0)

    def test_average_per_arrow_over_several_matches(self):
        self._match([(10, 8)], sportjahr=2025)  # Satz 1: 18 Ringe
        self._match([(7, 6)], sportjahr=2024)  # Satz 1: 13 Ringe → 31 / 4 Pfeile = 7.75
        d = self.client.get(self.url()).json()
        self.assertEqual(d['sets'][0]['pass_count'], 2)
        self.assertEqual(d['sets'][0]['average'], 7.75)
        self.assertEqual(d['overall_average'], 7.75)

    def test_incomplete_passe_ignored(self):
        self._match([(10, 10), (None, 5), (9, 9)])
        d = self.client.get(self.url()).json()
        self.assertEqual([s['pass_count'] for s in d['sets']], [1, 0, 1, 0, 0])

    def test_season_filter_vs_all(self):
        ev1 = self._match([(10, 10)], sportjahr=2025)
        self._match([(0, 0)], sportjahr=2024)
        self.assertEqual(self.client.get(self.url(event_id=ev1.id)).json()['overall_average'], 10.0)
        self.assertEqual(self.client.get(self.url()).json()['overall_average'], 5.0)

    def test_empty_data_no_division_by_zero(self):
        d = self.client.get(self.url()).json()
        self.assertIsNone(d['overall_average'])
        self.assertEqual(len(d['sets']), 5)
        self.assertTrue(all(s['pass_count'] == 0 and s['average'] is None for s in d['sets']))

    def test_phase_1_excluded(self):
        ev = self._match([(10, 10)], phase=GEPLANT)
        self.assertEqual(self.client.get(self.url(event_id=ev.id)).status_code, 404)
        self.assertIsNone(self.client.get(self.url()).json()['overall_average'])

    def test_unknown_member_and_event_404(self):
        self.assertEqual(self.client.get(self.url(member_id=999999)).status_code, 404)
        self.assertEqual(self.client.get(self.url(event_id=999999)).status_code, 404)

    def test_member_without_scores_in_event_404(self):
        ev = self._match([(10, 10)])
        other = self.make_mitglied(self.verein, vorname='Eva', nachname='Muster')
        self.assertEqual(self.client.get(self.url(member_id=other.id, event_id=ev.id)).status_code, 404)

    def test_anonymised_member_ok(self):
        from django.utils import timezone
        ev = self._match([(7, 8)])
        self.member.vorname = 'Anonym'
        self.member.nachname = '[DSGVO-gelöscht]'
        self.member.dsgvo_geloescht_am = timezone.now()
        self.member.save()
        r = self.client.get(self.url(event_id=ev.id))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['sets'][0]['average'], 7.5)
