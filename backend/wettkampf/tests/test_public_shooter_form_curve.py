"""Tests für `GET /api/public/shooters/{member_id}/form-curve` (Issue #173)."""
import datetime

from tests_base import BaseAPITestCase

from wettkampf.models import Mannschaftsmitglied, Match, Passe, Veranstaltung, Wettkampftag

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT


class FormCurveTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.verein = self.make_verein()
        self.member = self.make_mitglied(self.verein)

    def _event(self, phase=LAUFEND, sportjahr=2026):
        ev = self.make_veranstaltung(name=f'V{sportjahr}{phase}', sportjahr=sportjahr, phase=phase)
        team = self.make_mannschaft(self.verein, ev, sportjahr=sportjahr)
        mm = Mannschaftsmitglied.objects.create(mannschaft=team, vereinsmitglied=self.member)
        return ev, team, mm

    def _day(self, ev, team, mm, tag, matches):
        """matches: list of lists of (a, b) tuples — one inner list per match on that day."""
        day, _ = Wettkampftag.objects.get_or_create(
            veranstaltung=ev, tag=tag, defaults={'datum': datetime.date(2026, 10, tag)}
        )
        for n, values in enumerate(matches, start=1):
            match = Match.objects.create(wettkampftag=day, nr=n, begegnung=n, mannschaft=team,
                                         scheibennummer=n)
            for i, (a, b) in enumerate(values, start=1):
                Passe.objects.create(match=match, mannschaftsmitglied=mm, lfd_nr=i,
                                     ringzahl_pfeil1=a, ringzahl_pfeil2=b)
        return day

    def url(self, member_id=None, event_id=None):
        u = f'/api/public/shooters/{member_id or self.member.id}/form-curve'
        return u + (f'?event_id={event_id}' if event_id is not None else '')

    def test_multiple_days_and_moving_average(self):
        ev, team, mm = self._event()
        self._day(ev, team, mm, 1, [[(10, 10)] * 2])        # avg 10.00, 2 passes
        self._day(ev, team, mm, 2, [[(5, 5)] * 2])          # avg 5.00
        self._day(ev, team, mm, 3, [[(0, 0)] * 4])          # avg 0.00, 4 passes
        self._day(ev, team, mm, 4, [[(8, 8)] * 1])          # avg 8.00, 1 pass
        r = self.client.get(self.url(event_id=ev.id))  # unauthenticated
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d['event_id'], ev.id)
        self.assertEqual(d['season'], '2026/2027')
        self.assertEqual([x['day_number'] for x in d['days']], [1, 2, 3, 4])
        self.assertEqual([x['pass_count'] for x in d['days']], [2, 2, 4, 1])
        self.assertEqual([x['average'] for x in d['days']], [10.0, 5.0, 0.0, 8.0])
        self.assertEqual(d['days'][0]['date'], '2026-10-01')
        # window < 3 at the start, weighted (not average of averages) afterwards
        self.assertEqual(d['days'][0]['moving_average'], 10.0)
        self.assertEqual(d['days'][1]['moving_average'], 7.5)
        self.assertEqual(d['days'][2]['moving_average'], 3.75)   # (40+20+0) / (2*8)
        self.assertEqual(d['days'][3]['moving_average'], 2.57)   # days 2-4: (20+0+16) / (2*7)
        # season: 76 ring points over 9 passes = 18 arrows
        self.assertEqual(d['season_average'], 4.22)

    def test_several_matches_one_day_count_as_one(self):
        ev, team, mm = self._event()
        self._day(ev, team, mm, 1, [[(10, 10)], [(6, 6)]])
        d = self.client.get(self.url(event_id=ev.id)).json()
        self.assertEqual(len(d['days']), 1)
        self.assertEqual(d['days'][0]['pass_count'], 2)
        self.assertEqual(d['days'][0]['average'], 8.0)

    def test_missing_day_omitted_and_incomplete_passe_ignored(self):
        ev, team, mm = self._event()
        self._day(ev, team, mm, 1, [[(10, 10)]])
        self._day(ev, team, mm, 2, [[(7, None)]])  # no complete passe → day omitted
        self._day(ev, team, mm, 3, [[(6, 6)]])
        d = self.client.get(self.url(event_id=ev.id)).json()
        self.assertEqual([x['day_number'] for x in d['days']], [1, 3])
        self.assertEqual(d['days'][1]['moving_average'], 8.0)

    def test_event_id_required(self):
        self.assertEqual(self.client.get(self.url()).status_code, 422)

    def test_phase_1_404(self):
        ev, team, mm = self._event(phase=GEPLANT)
        self._day(ev, team, mm, 1, [[(10, 10)]])
        self.assertEqual(self.client.get(self.url(event_id=ev.id)).status_code, 404)

    def test_unknown_member_and_event_404(self):
        ev, team, mm = self._event()
        self._day(ev, team, mm, 1, [[(10, 10)]])
        self.assertEqual(self.client.get(self.url(member_id=999999, event_id=ev.id)).status_code, 404)
        self.assertEqual(self.client.get(self.url(event_id=999999)).status_code, 404)

    def test_member_without_scores_404(self):
        ev, team, mm = self._event()
        self._day(ev, team, mm, 1, [[(10, 10)]])
        other = self.make_mitglied(self.verein, vorname='Eva', nachname='Muster')
        self.assertEqual(self.client.get(self.url(member_id=other.id, event_id=ev.id)).status_code, 404)
