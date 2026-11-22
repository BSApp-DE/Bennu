"""Tests für `GET /api/public/teams/{team_id}/comparison` (Issue #177)."""
from tests_base import BaseAPITestCase

from wettkampf.api.scoring import _calc_und_speichere_punkte
from wettkampf.models import Liga, Mannschaftsmitglied, Match, Passe, Veranstaltung

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT

WIN = [(9, 1)] * 4 + [(1, 9)]  # 8:2 Satzpunkte für Heim
DRAW = [(9, 1), (9, 1), (1, 9), (1, 9), (5, 5)]  # 5:5


class TeamComparisonTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.setup_event(Liga.Modus.SATZSYSTEM)

    def setup_event(self, modus, phase=LAUFEND):
        liga = self.make_liga(modus=modus)
        self.ev = self.make_veranstaltung(liga=liga, phase=phase)
        self.days = {}
        self.team = self.make_team('Heim', 1)
        self.opp = self.make_team('Gast', 2)
        self.nr = 0

    def make_team(self, name, nummer, ev=None):
        ev = ev or self.ev
        t = self.make_mannschaft(
            self.make_verein(name=name, identifier=f'{name.lower()}{ev.id}{nummer}'), ev, nummer=nummer
        )
        t.mm = Mannschaftsmitglied.objects.create(
            mannschaft=t, vereinsmitglied=self.make_mitglied(t.verein)
        )
        return t

    def day(self, tag):
        if tag not in self.days:
            self.days[tag] = self.make_wettkampftag(self.ev, tag=tag)
        return self.days[tag]

    def encounter(self, home, away, sets=(), tag=1, vorteil_heim=None, calc=True):
        self.nr += 1
        day = self.day(tag)
        mh = Match.objects.create(wettkampftag=day, nr=self.nr, begegnung=1, mannschaft=home,
                                  scheibennummer=1, vorteil_heim=vorteil_heim)
        ma = Match.objects.create(wettkampftag=day, nr=self.nr, begegnung=1, mannschaft=away,
                                  scheibennummer=2)
        for i, (h, a) in enumerate(sets, start=1):
            Passe.objects.create(match=mh, mannschaftsmitglied=home.mm, lfd_nr=i,
                                 ringzahl_pfeil1=h, ringzahl_pfeil2=0)
            Passe.objects.create(match=ma, mannschaftsmitglied=away.mm, lfd_nr=i,
                                 ringzahl_pfeil1=a, ringzahl_pfeil2=0)
        if calc:
            _calc_und_speichere_punkte(mh, ma)
        return mh, ma

    def url(self, team=None, opp=None, with_opp=True):
        u = f'/api/public/teams/{(team or self.team).id}/comparison'
        return u + (f'?opponent_id={(opp or self.opp).id}' if with_opp else '')

    def test_two_meetings_win_and_loss_unauthenticated(self):
        h1, _ = self.encounter(self.team, self.opp, WIN, tag=1)
        h2, _ = self.encounter(self.opp, self.team, WIN, tag=2)  # Rückspiel: Gegner gewinnt zuhause
        r = self.client.get(self.url())
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d['team'], {'id': self.team.id, 'name': 'Heim'})
        self.assertEqual(d['opponent'], {'id': self.opp.id, 'name': 'Gast 2'})
        self.assertEqual((d['wins'], d['draws'], d['losses']), (1, 0, 1))
        self.assertEqual((d['set_points_for'], d['set_points_against']), (8 + 2, 2 + 8))
        e1, e2 = d['encounters']
        self.assertEqual([e1['match_day_number'], e2['match_day_number']], [1, 2])
        self.assertEqual(e1['match_id'], h1.id)  # Heim-Match
        self.assertEqual(e2['match_id'], h2.id)
        self.assertEqual((e1['set_points_for'], e1['set_points_against']), (8, 2))
        self.assertEqual((e1['match_points_for'], e1['match_points_against']), (2, 0))
        self.assertEqual((e2['set_points_for'], e2['set_points_against']), (2, 8))
        self.assertEqual((e2['match_points_for'], e2['match_points_against']), (0, 2))
        self.assertEqual(e1['match_day_id'], self.days[1].id)
        self.assertEqual(e1['date'], '2025-09-01')

    def test_symmetric_view_from_opponent(self):
        self.encounter(self.team, self.opp, WIN)
        d = self.client.get(self.url(self.opp, self.team)).json()
        self.assertEqual((d['wins'], d['losses']), (0, 1))
        self.assertEqual((d['set_points_for'], d['set_points_against']), (2, 8))

    def test_draw(self):
        self.encounter(self.team, self.opp, DRAW)
        d = self.client.get(self.url()).json()
        self.assertEqual((d['wins'], d['draws'], d['losses']), (0, 1, 0))

    def test_no_common_encounter(self):
        third = self.make_team('Dritt', 1)
        self.encounter(self.team, third, WIN)  # nicht gegen den Gegner
        d = self.client.get(self.url()).json()
        self.assertEqual(d['encounters'], [])
        self.assertEqual((d['wins'], d['draws'], d['losses']), (0, 0, 0))
        self.assertEqual((d['set_points_for'], d['set_points_against']), (0, 0))

    def test_ko_decided_and_open_shoot_off(self):
        self.setup_event(Liga.Modus.KOSYSTEM)
        self.encounter(self.team, self.opp, DRAW, tag=1, vorteil_heim=True)  # entschieden → Sieg
        self.encounter(self.team, self.opp, DRAW, tag=2)  # Stechen offen → nicht in Bilanz
        d = self.client.get(self.url()).json()
        self.assertEqual((d['wins'], d['draws'], d['losses']), (1, 0, 0))
        self.assertEqual(len(d['encounters']), 2)
        self.assertEqual(d['encounters'][1]['set_points_for'], 5)
        self.assertIsNone(d['encounters'][1]['match_points_for'])
        self.assertEqual(d['set_points_for'], 10)

    def test_unplayed_encounter_listed_with_nulls(self):
        self.encounter(self.team, self.opp, tag=1, calc=False)
        self.encounter(self.team, self.opp, WIN, tag=2)
        d = self.client.get(self.url()).json()
        self.assertEqual(len(d['encounters']), 2)
        first = d['encounters'][0]
        self.assertEqual(first['match_day_number'], 1)
        for k in ('set_points_for', 'set_points_against', 'match_points_for', 'match_points_against'):
            self.assertIsNone(first[k])
        self.assertEqual((d['wins'], d['set_points_for']), (1, 8))

    def test_opponent_in_other_event_404(self):
        other_ev = self.make_veranstaltung(name='Andere', liga=self.ev.liga, phase=LAUFEND, sportjahr=2024)
        stranger = self.make_team('Fremd', 1, ev=other_ev)
        self.assertEqual(self.client.get(self.url(opp=stranger)).status_code, 404)

    def test_same_team_400(self):
        self.assertEqual(self.client.get(self.url(opp=self.team)).status_code, 400)

    def test_opponent_required_422(self):
        self.assertEqual(self.client.get(self.url(with_opp=False)).status_code, 422)

    def test_unknown_ids_and_phase_1_404(self):
        self.assertEqual(
            self.client.get(f'/api/public/teams/999999/comparison?opponent_id={self.opp.id}').status_code, 404
        )
        self.assertEqual(
            self.client.get(f'/api/public/teams/{self.team.id}/comparison?opponent_id=999999').status_code, 404
        )
        self.setup_event(Liga.Modus.SATZSYSTEM, phase=GEPLANT)
        self.assertEqual(self.client.get(self.url()).status_code, 404)
