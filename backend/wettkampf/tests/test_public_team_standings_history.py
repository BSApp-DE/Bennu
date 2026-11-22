"""Tests für `GET /api/public/teams/{team_id}/standings-history` (Issue #185)."""
import datetime

from django.db import connection
from django.test.utils import CaptureQueriesContext

from tests_base import BaseAPITestCase

from wettkampf.models import Mannschaft, MannschaftVorteil, Match, Veranstaltung, Wettkampftag

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT


class StandingsHistoryTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.ev = self.make_veranstaltung(phase=LAUFEND)
        # T1 und T2 gehören zum selben Verein (Nummer 1 und 2)
        self.v_a = self.make_verein(name='Alpha', identifier='alpha')
        self.t1 = Mannschaft.objects.create(verein=self.v_a, sportjahr=2025, nummer=1,
                                            veranstaltung=self.ev, startposition=1)
        self.t2 = Mannschaft.objects.create(verein=self.v_a, sportjahr=2025, nummer=2,
                                            veranstaltung=self.ev, startposition=2)
        self.t3 = Mannschaft.objects.create(verein=self.make_verein(name='Beta', identifier='beta'),
                                            sportjahr=2025, nummer=1, veranstaltung=self.ev, startposition=3)
        self.t4 = Mannschaft.objects.create(verein=self.make_verein(name='Gamma', identifier='gamma'),
                                            sportjahr=2025, nummer=1, veranstaltung=self.ev, startposition=4)
        self.days = {}
        self.nr = 0

    def day(self, tag):
        if tag not in self.days:
            self.days[tag] = Wettkampftag.objects.create(
                veranstaltung=self.ev, tag=tag, datum=datetime.date(2025, 9, tag)
            )
        return self.days[tag]

    def encounter(self, tag, home, away, sp, mp, begegnung=1, nr=None):
        """sp/mp: (heim, gast)."""
        if nr is None:
            self.nr += 1
            nr = self.nr
        day = self.day(tag)
        mh = Match.objects.create(wettkampftag=day, nr=nr, begegnung=begegnung, mannschaft=home,
                                  scheibennummer=begegnung * 2 - 1, satzpunkte=sp[0], matchpunkte=mp[0])
        ma = Match.objects.create(wettkampftag=day, nr=nr, begegnung=begegnung, mannschaft=away,
                                  scheibennummer=begegnung * 2, satzpunkte=sp[1], matchpunkte=mp[1])
        return mh, ma

    def url(self, team):
        return f'/api/public/teams/{team.id}/standings-history'

    def test_multi_day_progression_unauthenticated(self):
        h1, _ = self.encounter(1, self.t1, self.t3, (8, 2), (2, 0), begegnung=1)
        self.encounter(1, self.t2, self.t4, (6, 4), (2, 0), begegnung=2)
        h2, _ = self.encounter(2, self.t3, self.t1, (7, 3), (2, 0), begegnung=1)  # T1 verliert auswärts
        self.encounter(2, self.t4, self.t2, (2, 8), (0, 2), begegnung=2)
        r = self.client.get(self.url(self.t1))
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual((d['team_id'], d['season'], d['team_count']), (self.t1.id, '2025/2026', 4))
        self.assertEqual([x['day_number'] for x in d['days']], [1, 2])
        d1, d2 = d['days']
        self.assertEqual((d1['rank'], d1['match_points'], d1['set_points_net']), (1, 2, 6))
        self.assertEqual(d1['date'], '2025-09-01')
        self.assertEqual(d1['match_day_id'], self.days[1].id)
        self.assertFalse(d1['has_advantage'])
        self.assertEqual(d1['encounters'], [{
            'round': 1, 'opponent_name': 'Beta', 'match_id': h1.id, 'set_points_for': 8,
            'set_points_against': 2, 'match_points_for': 2, 'match_points_against': 0, 'outcome': 'W',
        }])
        self.assertEqual((d1['day_match_points'], d1['day_set_points_for'], d1['day_set_points_against']), (2, 8, 2))
        self.assertEqual((d1['day_wins'], d1['day_draws'], d1['day_losses']), (1, 0, 0))
        # Tag 2: kumuliert 2 MP, Netto 6 - 4 = 2; Heim-Match-ID bleibt die des Gegners (Heim)
        self.assertEqual((d2['match_points'], d2['set_points_net']), (2, 2))
        e2 = d2['encounters'][0]
        self.assertEqual(e2['match_id'], h2.id)
        self.assertEqual(e2['outcome'], 'L')
        self.assertEqual((e2['set_points_for'], e2['set_points_against']), (3, 7))
        self.assertEqual((d2['day_match_points'], d2['day_wins'], d2['day_losses']), (0, 0, 1))
        # T2 (4 MP) vorn; T1 und T3 je 2 MP, T1 hat die bessere Satzdifferenz (+2 gegen -2)
        self.assertEqual(d2['rank'], 2)

    def test_two_teams_of_same_verein_have_own_histories(self):
        self.encounter(1, self.t1, self.t3, (8, 2), (2, 0), begegnung=1)
        self.encounter(1, self.t2, self.t4, (2, 8), (0, 2), begegnung=2)
        d1 = self.client.get(self.url(self.t1)).json()['days'][0]
        d2 = self.client.get(self.url(self.t2)).json()['days'][0]
        self.assertEqual((d1['match_points'], d1['encounters'][0]['opponent_name']), (2, 'Beta'))
        self.assertEqual((d2['match_points'], d2['encounters'][0]['opponent_name']), (0, 'Gamma'))
        self.assertEqual(d1['rank'], 1)
        # T2 und T3 punktgleich (0 MP, Netto -6) → Startposition entscheidet (T2 vor T3)
        self.assertEqual(d2['rank'], 3)

    def test_tie_with_advantage_star(self):
        self.encounter(1, self.t1, self.t2, (5, 5), (1, 1), begegnung=1)
        self.encounter(1, self.t3, self.t4, (5, 5), (1, 1), begegnung=2)
        MannschaftVorteil.objects.create(wettkampftag=self.day(1), mannschaft=self.t4)
        d = self.client.get(self.url(self.t4)).json()['days'][0]
        self.assertTrue(d['has_advantage'])
        self.assertEqual(d['rank'], 1)  # alles gleich → Stern entscheidet
        self.assertEqual(d['encounters'][0]['outcome'], 'D')
        self.assertEqual((d['day_wins'], d['day_draws'], d['day_losses']), (0, 1, 0))
        d_other = self.client.get(self.url(self.t1)).json()['days'][0]
        self.assertFalse(d_other['has_advantage'])
        self.assertEqual(d_other['rank'], 2)

    def test_team_without_encounter_on_scored_day_has_no_encounters(self):
        self.encounter(1, self.t1, self.t2, (8, 2), (2, 0))
        d = self.client.get(self.url(self.t3)).json()
        self.assertEqual(len(d['days']), 1)
        day = d['days'][0]
        self.assertEqual(day['encounters'], [])
        self.assertEqual((day['day_match_points'], day['day_set_points_for'], day['day_wins']), (0, 0, 0))
        self.assertEqual(day['match_points'], 0)

    def test_all_encounters_of_a_day_are_listed_in_round_order(self):
        # Ein Spieltag mit mehreren Runden: Sieg, Niederlage, Unentschieden
        e3, _ = self.encounter(1, self.t1, self.t4, (5, 5), (1, 1), nr=3)
        e1, _ = self.encounter(1, self.t1, self.t3, (8, 2), (2, 0), nr=1)
        e2, _ = self.encounter(1, self.t2, self.t1, (7, 3), (2, 0), nr=2)  # T1 gewinnt nicht: Niederlage auswärts
        day = self.client.get(self.url(self.t1)).json()['days'][0]
        self.assertEqual([e['round'] for e in day['encounters']], [1, 2, 3])
        self.assertEqual([e['opponent_name'] for e in day['encounters']], ['Beta', 'Alpha 2', 'Gamma'])
        self.assertEqual([e['outcome'] for e in day['encounters']], ['W', 'L', 'D'])
        self.assertEqual([e['match_id'] for e in day['encounters']], [e1.id, e2.id, e3.id])
        self.assertEqual((day['day_wins'], day['day_draws'], day['day_losses']), (1, 1, 1))
        self.assertEqual(day['day_match_points'], 2 + 0 + 1)
        self.assertEqual((day['day_set_points_for'], day['day_set_points_against']), (8 + 3 + 5, 2 + 7 + 5))
        # Tagessumme == Zuwachs der kumulierten Matchpunkte
        self.assertEqual(day['match_points'], day['day_match_points'])

    def test_day_match_points_sum_to_cumulative_total(self):
        self.encounter(1, self.t1, self.t3, (8, 2), (2, 0), nr=1)
        self.encounter(1, self.t1, self.t4, (5, 5), (1, 1), nr=2)
        self.encounter(2, self.t1, self.t2, (6, 4), (2, 0), nr=1)
        d1, d2 = self.client.get(self.url(self.t1)).json()['days']
        self.assertEqual((d1['day_match_points'], d1['match_points']), (3, 3))
        self.assertEqual((d2['day_match_points'], d2['match_points']), (2, 5))

    def test_unscored_day_not_listed(self):
        self.encounter(1, self.t1, self.t2, (8, 2), (2, 0))
        self.encounter(2, self.t1, self.t3, (4, 4), (None, None))  # Stechen offen / nicht gewertet
        d = self.client.get(self.url(self.t1)).json()
        self.assertEqual([x['day_number'] for x in d['days']], [1])

    def test_no_scored_matches_gives_empty_list(self):
        d = self.client.get(self.url(self.t1)).json()
        self.assertEqual(d['days'], [])
        self.assertEqual(d['team_count'], 4)

    def test_query_count_independent_of_number_of_days(self):
        self.encounter(1, self.t1, self.t3, (8, 2), (2, 0), begegnung=1)
        with CaptureQueriesContext(connection) as few:
            self.client.get(self.url(self.t1))
        for tag in range(2, 7):
            self.encounter(tag, self.t1, self.t3, (8, 2), (2, 0), begegnung=1)
        with CaptureQueriesContext(connection) as many:
            r = self.client.get(self.url(self.t1))
        self.assertEqual(len(r.json()['days']), 6)
        self.assertEqual(len(few), len(many))

    def test_404_unknown_phase_1_and_no_event(self):
        self.assertEqual(self.client.get('/api/public/teams/999999/standings-history').status_code, 404)
        self.ev.phase = GEPLANT
        self.ev.save()
        self.assertEqual(self.client.get(self.url(self.t1)).status_code, 404)
        loose = self.make_mannschaft(self.make_verein(name='Lose', identifier='lose'))
        self.assertEqual(self.client.get(self.url(loose)).status_code, 404)
