"""Tests für `GET /api/public/teams/{team_id}/comeback` (Issue #189)."""
from tests_base import BaseAPITestCase

from wettkampf.api.scoring import _calc_und_speichere_punkte
from wettkampf.models import Liga, Mannschaftsmitglied, Match, Passe, Veranstaltung

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT

W = (9, 1)  # Satz gewonnen: 2:0
L = (1, 9)  # Satz verloren: 0:2
D = (5, 5)  # Gleichstand beider Summen > 0 → 1:1


class TeamComebackTests(BaseAPITestCase):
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

    def encounter(self, sets, vorteil_heim=None, calc=True, home=None, away=None):
        home, away = home or self.team, away or self.opp
        self.nr += 1
        mh = Match.objects.create(wettkampftag=self.day, nr=self.nr, begegnung=1, mannschaft=home,
                                  scheibennummer=1, vorteil_heim=vorteil_heim)
        ma = Match.objects.create(wettkampftag=self.day, nr=self.nr, begegnung=1, mannschaft=away,
                                  scheibennummer=2)
        for i, (h, a) in enumerate(sets, start=1):
            for match, team, rings in ((mh, home, h), (ma, away, a)):
                if rings is None:
                    continue
                Passe.objects.create(match=match, mannschaftsmitglied=team.mm, lfd_nr=i,
                                     ringzahl_pfeil1=min(rings, 10), ringzahl_pfeil2=max(rings - 10, 0))
        if calc:
            _calc_und_speichere_punkte(mh, ma)
        return mh, ma

    def url(self, qs='', team=None):
        return f'/api/public/teams/{(team or self.team).id}/comeback{qs}'

    def test_comeback_win_unauthenticated(self):
        mh, _ = self.encounter([L, L, W, W, W])  # 0:4 zurück, dann 6:4
        r = self.client.get(self.url())
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d['deficit'], 4)  # Default
        self.assertEqual(d['deficits'], {'total': 1, 'turned': 1, 'drawn': 0, 'lost': 0, 'comeback_rate': 100.0})
        self.assertEqual(d['lead_surrendered'], {'total': 0, 'surrendered': 0, 'rate': None})
        self.assertEqual(len(d['encounters']), 1)
        e = d['encounters'][0]
        self.assertEqual(e['type'], 'deficit')
        self.assertEqual(e['outcome'], 'W')
        self.assertEqual(e['progression'], [[0, 2], [0, 4], [2, 4], [4, 4], [6, 4]])
        self.assertEqual((e['match_id'], e['opponent_name'], e['match_day_number']), (mh.id, 'Gast 2', 1))
        self.assertEqual(e['date'], '2025-09-01')

    def test_comeback_draw_and_lost(self):
        self.encounter([L, L, W, W, D])  # 5:5 → unentschieden
        self.encounter([L, L, L, W, W])  # 0:6 verloren (Rückstand 4 nach Satz 2)
        d = self.client.get(self.url()).json()
        self.assertEqual(d['deficits'], {'total': 2, 'turned': 0, 'drawn': 1, 'lost': 1, 'comeback_rate': 0.0})
        self.assertEqual(sorted(e['outcome'] for e in d['encounters']), ['D', 'L'])

    def test_lost_despite_lead_is_surrendered(self):
        self.encounter([W, W, L, L, L])  # 4:0 vorn, dann 4:6
        d = self.client.get(self.url()).json()
        self.assertEqual(d['lead_surrendered'], {'total': 1, 'surrendered': 1, 'rate': 100.0})
        self.assertEqual(d['deficits']['total'], 0)
        e = d['encounters'][0]
        self.assertEqual((e['type'], e['outcome']), ('lead', 'L'))
        self.assertEqual(e['progression'][-1], [4, 6])

    def test_lead_won_not_surrendered_and_match_ending_after_three_sets(self):
        self.encounter([W, W, W])  # 6:0, Vorsprung 4 nach Satz 2, gewonnen
        d = self.client.get(self.url()).json()
        self.assertEqual(d['lead_surrendered'], {'total': 1, 'surrendered': 0, 'rate': 0.0})
        self.assertEqual(d['encounters'][0]['progression'], [[2, 0], [4, 0], [6, 0]])

    def test_lead_drawn_is_surrendered(self):
        self.encounter([W, W, L, L, D])  # 4:0, dann 5:5
        d = self.client.get(self.url()).json()
        self.assertEqual(d['lead_surrendered'], {'total': 1, 'surrendered': 1, 'rate': 100.0})

    def test_trail_exactly_below_threshold(self):
        self.encounter([L, W, W, W])  # maximal 2 zurück, 6:2 gewonnen
        d4 = self.client.get(self.url()).json()
        self.assertEqual(d4['deficits']['total'], 0)  # Z = 4: 2 Satzpunkte Rückstand reichen nicht
        d2 = self.client.get(self.url('?deficit=2')).json()
        self.assertEqual(d2['deficit'], 2)
        self.assertEqual(d2['deficits'], {'total': 1, 'turned': 1, 'drawn': 0, 'lost': 0, 'comeback_rate': 100.0})

    def test_trail_exactly_at_threshold_counts(self):
        self.encounter([L, L, W, W, W])
        self.assertEqual(self.client.get(self.url('?deficit=4')).json()['deficits']['total'], 1)

    def test_encounter_can_appear_as_both_types(self):
        self.encounter([L, W, W, W], )  # Z=2: 0:2 zurück, später 4:2 vorn
        d = self.client.get(self.url('?deficit=2')).json()
        self.assertEqual(sorted(e['type'] for e in d['encounters']), ['deficit', 'lead'])
        self.assertEqual(d['deficits']['total'], 1)
        self.assertEqual(d['lead_surrendered'], {'total': 1, 'surrendered': 0, 'rate': 0.0})
        self.assertEqual(len({e['match_id'] for e in d['encounters']}), 1)

    def test_progression_stops_at_first_incomplete_set(self):
        self.encounter([W, (9, None), W, W, W])  # Satz 2 nur einseitig erfasst
        d = self.client.get(self.url('?deficit=2')).json()
        e = d['encounters'][0]  # Vorsprung 2 nach Satz 1
        self.assertEqual(e['type'], 'lead')
        self.assertEqual(e['progression'], [[2, 0]])

    def test_unfinished_encounter_ignored(self):
        self.encounter([L, L])  # 0:4 nach zwei Sätzen, Match nicht beendet
        d = self.client.get(self.url()).json()
        self.assertEqual(d['deficits']['total'], 0)
        self.assertEqual(d['encounters'], [])

    def test_ko_open_shoot_off_not_counted(self):
        self.setup_event(Liga.Modus.KOSYSTEM)
        self.encounter([L, L, W, W, D])  # 5:5, Stechen offen
        self.assertEqual(self.client.get(self.url()).json()['deficits']['total'], 0)
        self.encounter([L, L, W, W, D], vorteil_heim=True)  # entschieden → gewonnen
        d = self.client.get(self.url()).json()
        self.assertEqual(d['deficits'], {'total': 1, 'turned': 1, 'drawn': 0, 'lost': 0, 'comeback_rate': 100.0})

    def test_encounter_without_satzpunkte_ignored(self):
        self.encounter([L, L, W, W, W], calc=False)
        self.assertEqual(self.client.get(self.url()).json()['encounters'], [])

    def test_no_encounters_no_division_by_zero(self):
        d = self.client.get(self.url()).json()
        self.assertEqual(d['deficits'], {'total': 0, 'turned': 0, 'drawn': 0, 'lost': 0, 'comeback_rate': None})
        self.assertEqual(d['lead_surrendered'], {'total': 0, 'surrendered': 0, 'rate': None})
        self.assertEqual(d['encounters'], [])

    def test_match_id_is_home_match_when_team_is_away(self):
        mh, _ = self.encounter([W, W, W], home=self.opp, away=self.team)  # Team ist Gast: 0:6 verloren
        d = self.client.get(self.url('?deficit=2')).json()
        self.assertEqual(d['encounters'][0]['match_id'], mh.id)
        self.assertEqual(d['encounters'][0]['opponent_name'], 'Gast 2')
        self.assertEqual(d['encounters'][0]['outcome'], 'L')

    def test_invalid_deficit_422(self):
        for qs in ('?deficit=3', '?deficit=0', '?deficit=6', '?deficit=abc'):
            self.assertEqual(self.client.get(self.url(qs)).status_code, 422, qs)

    def test_404_unknown_phase1_and_no_event(self):
        self.assertEqual(self.client.get('/api/public/teams/999999/comeback').status_code, 404)
        self.ev.phase = GEPLANT
        self.ev.save()
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        loose = self.make_mannschaft(self.make_verein(name='Lose', identifier='lose'))
        self.assertEqual(self.client.get(self.url(team=loose)).status_code, 404)
