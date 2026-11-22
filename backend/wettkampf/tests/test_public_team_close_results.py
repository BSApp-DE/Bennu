"""Tests für `GET /api/public/teams/{team_id}/close-results` (Issue #187)."""
from tests_base import BaseAPITestCase

from wettkampf.api.scoring import _calc_und_speichere_punkte
from wettkampf.models import Liga, Mannschaftsmitglied, Match, Passe, Veranstaltung

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT

W = (9, 1)  # Satz gewonnen: 2:0 Satzpunkte, Ringdifferenz 8
L = (1, 9)
D = (5, 5)  # Gleichstand beider Summen > 0 → 1:1


class TeamCloseResultsTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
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
            self.make_verein(name=name, identifier=f'{name.lower()}{nummer}{self.ev.id}'), self.ev, nummer=nummer
        )
        t.mm = Mannschaftsmitglied.objects.create(
            mannschaft=t, vereinsmitglied=self.make_mitglied(t.verein)
        )
        return t

    def encounter(self, sets, vorteil_heim=None, calc=True):
        """sets: Liste von (Summe Team, Summe Gegner) je Satz (0-20)."""
        self.nr += 1
        mh = Match.objects.create(wettkampftag=self.day, nr=self.nr, begegnung=1, mannschaft=self.team,
                                  scheibennummer=1, vorteil_heim=vorteil_heim)
        ma = Match.objects.create(wettkampftag=self.day, nr=self.nr, begegnung=1, mannschaft=self.opp,
                                  scheibennummer=2)
        for i, (h, a) in enumerate(sets, start=1):
            for match, team, rings in ((mh, self.team, h), (ma, self.opp, a)):
                if rings is None:
                    continue
                Passe.objects.create(match=match, mannschaftsmitglied=team.mm, lfd_nr=i,
                                     ringzahl_pfeil1=min(rings, 10), ringzahl_pfeil2=max(rings - 10, 0))
        if calc:
            _calc_und_speichere_punkte(mh, ma)
        return mh, ma

    def url(self, qs='', team=None):
        return f'/api/public/teams/{(team or self.team).id}/close-results{qs}'

    def counts(self, d, key):
        return (d[key]['won'], d[key]['drawn'], d[key]['lost'], d[key]['total'])

    def test_close_sets_boundaries_and_outcomes_unauthenticated(self):
        # Differenzen: 2 (gewonnen), 3 (gewonnen, aber nicht knapp bei 2), 0 mit Ringen (unentschieden),
        # 0:0 (nicht gezählt), 2 (verloren)
        self.encounter([(10, 8), (10, 7), (5, 5), (0, 0), (8, 10)])
        r = self.client.get(self.url())
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual((d['set_rings'], d['match_set_points']), (2, 2))  # Defaults
        self.assertEqual(self.counts(d, 'sets'), (1, 1, 1, 3))
        self.assertEqual(d['sets']['win_rate'], 33.3)
        # Schwellen: genau X (2) knapp, X+1 (3) erst ab Schwelle 3
        self.assertEqual(self.counts(self.client.get(self.url('?set_rings=3')).json(), 'sets'), (2, 1, 1, 4))
        self.assertEqual(self.counts(self.client.get(self.url('?set_rings=1')).json(), 'sets'), (0, 1, 0, 1))
        self.assertEqual(self.counts(self.client.get(self.url('?set_rings=5')).json(), 'sets'), (2, 1, 1, 4))

    def test_close_matches_thresholds(self):
        self.encounter([W, L, W, L, W])  # 6:4 gewonnen, Abstand 2
        self.encounter([L, L, W, W, D])  # 5:5 unentschieden, Abstand 0
        self.encounter([W, W, W, D, L])  # 7:3 gewonnen, Abstand 4
        self.encounter([W, W, W])  # 6:0, Abstand 6 → nie knapp
        d = self.client.get(self.url()).json()
        self.assertEqual(self.counts(d, 'matches'), (1, 1, 0, 2))
        self.assertEqual(d['matches']['win_rate'], 50.0)
        d4 = self.client.get(self.url('?match_set_points=4')).json()
        self.assertEqual((d4['match_set_points'], self.counts(d4, 'matches')), (4, (2, 1, 0, 3)))

    def test_lost_close_match(self):
        self.encounter([L, W, L, W, L])  # 4:6
        d = self.client.get(self.url()).json()
        self.assertEqual(self.counts(d, 'matches'), (0, 0, 1, 1))
        self.assertEqual(d['matches']['win_rate'], 0.0)

    def test_unfinished_match_not_counted_but_complete_sets_are(self):
        self.encounter([(10, 9), (9, 10)])  # 2 Sätze → 2:2, nicht beendet
        d = self.client.get(self.url()).json()
        self.assertEqual(self.counts(d, 'matches'), (0, 0, 0, 0))
        self.assertIsNone(d['matches']['win_rate'])
        self.assertEqual(self.counts(d, 'sets'), (1, 0, 1, 2))

    def test_incomplete_set_ignored(self):
        self.encounter([(10, 9), (9, None), (8, 7)])  # Satz 2 nur einseitig erfasst
        d = self.client.get(self.url()).json()
        self.assertEqual(self.counts(d, 'sets'), (2, 0, 0, 2))

    def test_ko_open_shoot_off_not_counted_but_decided_is(self):
        self.setup_event(Liga.Modus.KOSYSTEM)
        self.encounter([L, L, W, W, D])  # 5:5 ohne Vorteil → matchpunkte None
        self.assertEqual(self.counts(self.client.get(self.url()).json(), 'matches'), (0, 0, 0, 0))
        self.encounter([L, L, W, W, D], vorteil_heim=True)  # Stechen entschieden → Sieg
        self.assertEqual(self.counts(self.client.get(self.url()).json(), 'matches'), (1, 0, 0, 1))

    def test_encounter_without_satzpunkte_ignored(self):
        self.encounter([W, W, W], calc=False)
        d = self.client.get(self.url()).json()
        self.assertEqual(self.counts(d, 'sets'), (0, 0, 0, 0))
        self.assertEqual(self.counts(d, 'matches'), (0, 0, 0, 0))

    def test_no_encounters_no_division_by_zero(self):
        d = self.client.get(self.url()).json()
        self.assertEqual(d['sets'], {'total': 0, 'won': 0, 'drawn': 0, 'lost': 0, 'win_rate': None})
        self.assertEqual(d['matches'], {'total': 0, 'won': 0, 'drawn': 0, 'lost': 0, 'win_rate': None})

    def test_invalid_thresholds_422(self):
        for qs in ('?set_rings=4', '?set_rings=0', '?match_set_points=3', '?match_set_points=6',
                   '?set_rings=abc'):
            self.assertEqual(self.client.get(self.url(qs)).status_code, 422, qs)

    def test_perspective_of_opponent(self):
        self.encounter([W, L, W, L, W])
        d = self.client.get(self.url(team=self.opp)).json()
        self.assertEqual(self.counts(d, 'matches'), (0, 0, 1, 1))

    def test_404_unknown_phase1_and_no_event(self):
        self.assertEqual(self.client.get('/api/public/teams/999999/close-results').status_code, 404)
        self.ev.phase = GEPLANT
        self.ev.save()
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        loose = self.make_mannschaft(self.make_verein(name='Lose', identifier='lose'))
        self.assertEqual(self.client.get(self.url(team=loose)).status_code, 404)
