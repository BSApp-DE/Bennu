"""Tests für `GET /api/public/teams/{team_id}/record` (Issue #175)."""
from tests_base import BaseAPITestCase

from wettkampf.api.scoring import _calc_und_speichere_punkte
from wettkampf.models import Liga, Mannschaftsmitglied, Match, Passe, Veranstaltung

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT

WIN = [(9, 1)] * 4 + [(1, 9)]          # 8:2 Satzpunkte → 4 Sätze gewonnen, 1 verloren
LOSS = [(1, 9)] * 4 + [(9, 1)]
DRAW = [(9, 1), (9, 1), (1, 9), (1, 9), (5, 5)]  # 2 gewonnen, 2 verloren, 1 unentschieden → 5:5


class TeamRecordTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.setup_event(Liga.Modus.SATZSYSTEM)

    def setup_event(self, modus, phase=LAUFEND):
        liga = self.make_liga(modus=modus)
        self.ev = self.make_veranstaltung(liga=liga, phase=phase)
        self.day = self.make_wettkampftag(self.ev)
        self.team = self.make_mannschaft(self.make_verein(name='Heim', identifier=f'heim{self.ev.id}'), self.ev)
        self.opp = self.make_mannschaft(self.make_verein(name='Gast', identifier=f'gast{self.ev.id}'), self.ev)
        self.mm = {
            t.id: Mannschaftsmitglied.objects.create(
                mannschaft=t, vereinsmitglied=self.make_mitglied(t.verein)
            )
            for t in (self.team, self.opp)
        }
        self.nr = 0

    def encounter(self, sets, home=None, away=None, vorteil_heim=None, calc=True):
        """sets: Liste von (heim, gast)-Satzsummen (je 0-10 für einen Pfeil)."""
        home, away = home or self.team, away or self.opp
        self.nr += 1
        mh = Match.objects.create(wettkampftag=self.day, nr=self.nr, begegnung=1, mannschaft=home,
                                  scheibennummer=1, vorteil_heim=vorteil_heim)
        ma = Match.objects.create(wettkampftag=self.day, nr=self.nr, begegnung=1, mannschaft=away,
                                  scheibennummer=2)
        for i, (h, a) in enumerate(sets, start=1):
            Passe.objects.create(match=mh, mannschaftsmitglied=self.mm[home.id], lfd_nr=i,
                                 ringzahl_pfeil1=h, ringzahl_pfeil2=0)
            Passe.objects.create(match=ma, mannschaftsmitglied=self.mm[away.id], lfd_nr=i,
                                 ringzahl_pfeil1=a, ringzahl_pfeil2=0)
        if calc:
            _calc_und_speichere_punkte(mh, ma)
        return mh, ma

    def url(self, team_id=None):
        return f'/api/public/teams/{team_id or self.team.id}/record'

    def test_mix_win_draw_loss_unauthenticated(self):
        self.encounter(WIN)
        self.encounter(DRAW)
        self.encounter(LOSS)
        r = self.client.get(self.url())
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual((d['wins'], d['draws'], d['losses'], d['encounters']), (1, 1, 1, 3))
        self.assertEqual((d['sets_won'], d['sets_drawn'], d['sets_lost']), (4 + 2 + 1, 1, 1 + 2 + 4))
        self.assertEqual(d['set_win_share'], 46.7)  # 7 / 15
        self.assertEqual((d['set_points_for'], d['set_points_against']), (8 + 5 + 2, 2 + 5 + 8))
        self.assertEqual(d['set_point_quota'], 50.0)

    def test_perspective_of_away_team(self):
        self.encounter(WIN)
        d = self.client.get(self.url(self.opp.id)).json()
        self.assertEqual((d['wins'], d['losses']), (0, 1))
        self.assertEqual((d['sets_won'], d['sets_lost']), (1, 4))
        self.assertEqual((d['set_points_for'], d['set_points_against']), (2, 8))

    def test_ko_decided_shoot_off(self):
        self.setup_event(Liga.Modus.KOSYSTEM)
        self.encounter(DRAW, vorteil_heim=True)
        d = self.client.get(self.url()).json()
        self.assertEqual((d['wins'], d['draws'], d['losses'], d['encounters']), (1, 0, 0, 1))

    def test_ko_open_shoot_off_not_counted_but_sets_count(self):
        self.setup_event(Liga.Modus.KOSYSTEM)
        self.encounter(DRAW)  # 5:5, kein Vorteil → matchpunkte None
        d = self.client.get(self.url()).json()
        self.assertEqual((d['wins'], d['draws'], d['losses'], d['encounters']), (0, 0, 0, 0))
        self.assertEqual((d['sets_won'], d['sets_drawn'], d['sets_lost']), (2, 1, 2))
        self.assertEqual(d['set_win_share'], 40.0)

    def test_incomplete_sets(self):
        self.encounter([(9, 1), (8, 2)])  # nur 2 von 5 Sätzen erfasst → noch kein Matchergebnis
        d = self.client.get(self.url()).json()
        self.assertEqual(d['encounters'], 0)
        self.assertEqual(d['sets_won'], 2)
        self.assertEqual(d['set_win_share'], 100.0)

    def test_encounter_without_satzpunkte_ignored(self):
        self.encounter(WIN, calc=False)
        d = self.client.get(self.url()).json()
        self.assertEqual(d['encounters'], 0)
        self.assertEqual(d['sets_won'], 0)

    def test_pair_with_single_row_ignored(self):
        mh, _ = self.encounter(WIN)
        Match.objects.exclude(id=mh.id).delete()
        d = self.client.get(self.url()).json()
        self.assertEqual(d['encounters'], 0)

    def test_no_encounters_no_division_by_zero(self):
        d = self.client.get(self.url()).json()
        self.assertEqual(d['encounters'], 0)
        self.assertIsNone(d['set_win_share'])
        self.assertIsNone(d['set_point_quota'])
        self.assertEqual(d['set_points_for'], 0)

    def test_zero_sets_all_zero_points(self):
        self.encounter([(0, 0)] * 5)  # 0:0 in allen Sätzen, nicht gezählt
        d = self.client.get(self.url()).json()
        self.assertEqual(d['sets_won'] + d['sets_drawn'] + d['sets_lost'], 0)
        self.assertIsNone(d['set_win_share'])
        self.assertIsNone(d['set_point_quota'])

    def test_phase_1_unknown_and_no_event_404(self):
        self.setup_event(Liga.Modus.SATZSYSTEM, phase=GEPLANT)
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        self.assertEqual(self.client.get(self.url(team_id=999999)).status_code, 404)
        loose = self.make_mannschaft(self.make_verein(name='Lose', identifier='lose'))
        self.assertEqual(self.client.get(self.url(team_id=loose.id)).status_code, 404)
