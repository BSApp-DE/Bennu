"""Tests für `GET /api/public/teams/{team_id}/result-profile` (Issue #179)."""
from unittest.mock import patch

from tests_base import BaseAPITestCase

from wettkampf.api.scoring import _calc_und_speichere_punkte
from wettkampf.models import Liga, Mannschaftsmitglied, Match, Passe, Veranstaltung

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT


class TeamResultProfileTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.ev = self.make_veranstaltung(liga=self.make_liga(modus=Liga.Modus.SATZSYSTEM), phase=LAUFEND)
        self.days = {}
        self.team = self.make_team('Heim', 1)
        self.opp = self.make_team('Gast', 2)
        self.nr = 0

    def make_team(self, name, nummer):
        t = self.make_mannschaft(
            self.make_verein(name=name, identifier=f'{name.lower()}{nummer}'), self.ev, nummer=nummer
        )
        t.mm = Mannschaftsmitglied.objects.create(
            mannschaft=t, vereinsmitglied=self.make_mitglied(t.verein)
        )
        return t

    def day(self, tag):
        if tag not in self.days:
            self.days[tag] = self.make_wettkampftag(self.ev, tag=tag)
        return self.days[tag]

    def encounter(self, sets, tag=1, home=None, away=None, penalty=None, calc=True):
        """sets: Liste von (heim, gast)-Satzsummen (Ringe je Satz, über zwei Pfeile verteilt)."""
        home, away = home or self.team, away or self.opp
        self.nr += 1
        day = self.day(tag)
        mh = Match.objects.create(wettkampftag=day, nr=self.nr, begegnung=1, mannschaft=home,
                                  scheibennummer=1, **(penalty or {}))
        ma = Match.objects.create(wettkampftag=day, nr=self.nr, begegnung=1, mannschaft=away,
                                  scheibennummer=2)
        for i, (h, a) in enumerate(sets, start=1):
            for match, mm, rings in ((mh, home.mm, h), (ma, away.mm, a)):
                Passe.objects.create(match=match, mannschaftsmitglied=mm, lfd_nr=i,
                                     ringzahl_pfeil1=min(rings, 10), ringzahl_pfeil2=max(rings - 10, 0))
        if calc:
            _calc_und_speichere_punkte(mh, ma)
        return mh, ma

    def url(self, team=None):
        return f'/api/public/teams/{(team or self.team).id}/result-profile'

    def test_clean_values_unauthenticated(self):
        # Team immer Heim; Summen 18 (5x) und 20 (5x)
        self.encounter([(18, 5)] * 5, tag=1)
        self.encounter([(20, 5)] * 5, tag=2)
        d = self.client.get(self.url()).json()
        self.assertEqual((d['set_count'], d['enough_data']), (10, True))
        self.assertEqual((d['average'], d['std_dev']), (19.0, 1.0))
        self.assertEqual(d['variation_coefficient'], 5.3)
        self.assertEqual(d['rating'], 'very_consistent')
        self.assertEqual(d['best']['rings'], 20)
        self.assertEqual(d['best']['match_day_number'], 2)
        self.assertEqual(d['worst']['rings'], 18)
        self.assertEqual(d['worst']['match_day_number'], 1)
        self.assertEqual(d['worst']['opponent_name'], 'Gast 2')
        self.assertEqual(d['worst']['date'], '2025-09-01')

    def test_best_worst_details_and_home_match_id(self):
        h1, _ = self.encounter([(30, 5), (10, 5), (20, 5), (20, 5), (20, 5)], tag=1)
        # Team als Gast-Zeile: match_id muss die Heim-Zeile des Gegners sein
        h2, a2 = self.encounter([(1, 40)] + [(1, 20)] * 4, tag=2, home=self.opp, away=self.team)
        d = self.client.get(self.url()).json()
        self.assertEqual(d['best']['rings'], 40)
        self.assertEqual((d['best']['set_number'], d['best']['match_day_number']), (1, 2))
        self.assertEqual(d['best']['match_id'], h2.id)
        self.assertEqual(d['best']['opponent_name'], 'Gast 2')
        self.assertEqual(d['worst']['rings'], 10)
        self.assertEqual(d['worst']['set_number'], 2)
        self.assertEqual(d['worst']['match_id'], h1.id)

    def test_ties_pick_earliest_match_day(self):
        self.encounter([(20, 5)] * 5, tag=2)
        self.encounter([(20, 5)] * 5, tag=1)
        d = self.client.get(self.url()).json()
        self.assertEqual(d['best']['match_day_number'], 1)
        self.assertEqual(d['worst']['match_day_number'], 1)
        self.assertEqual(d['best']['set_number'], 1)

    def _rating(self, cv):
        self.encounter([(10, 5)] * 5, tag=1)
        self.encounter([(10, 5)] * 5, tag=2)
        # mean 10 → std = cv / 10 liefert exakt den gewünschten Variationskoeffizienten
        with patch('statistics.pstdev', return_value=cv / 10):
            rating = self.client.get(self.url()).json()['rating']
        Passe.objects.all().delete()
        Match.objects.all().delete()
        self.nr = 0
        return rating

    def test_thresholds_boundaries(self):
        self.assertEqual(self._rating(5.9), 'very_consistent')
        self.assertEqual(self._rating(6.0), 'consistent')
        self.assertEqual(self._rating(9.9), 'consistent')
        self.assertEqual(self._rating(10.0), 'fluctuating')

    def test_too_few_sets(self):
        self.encounter([(18, 5)] * 5)
        d = self.client.get(self.url()).json()
        self.assertEqual(d['set_count'], 5)
        self.assertFalse(d['enough_data'])
        self.assertIsNone(d['rating'])
        self.assertEqual(d['average'], 18.0)
        self.assertIsNotNone(d['best'])

    def test_penalty_points_deducted(self):
        self.encounter([(20, 5)] * 5, penalty={'strafpunkte_satz1': 3, 'strafpunkte_satz2': 30})
        d = self.client.get(self.url()).json()
        self.assertEqual(d['worst']['rings'], 0)  # 20 - 30 → nicht negativ
        self.assertEqual(d['worst']['set_number'], 2)
        self.assertEqual(d['average'], round((17 + 0 + 20 * 3) / 5, 2))

    def test_incomplete_sets_ignored(self):
        self.encounter([(18, 5), (20, 5)])  # nur 2 von 5 Sätzen erfasst
        d = self.client.get(self.url()).json()
        self.assertEqual(d['set_count'], 2)

    def test_encounter_without_satzpunkte_ignored(self):
        self.encounter([(18, 5)] * 5, calc=False)
        self.assertEqual(self.client.get(self.url()).json()['set_count'], 0)

    def test_empty_data(self):
        d = self.client.get(self.url()).json()
        self.assertEqual(d['set_count'], 0)
        self.assertFalse(d['enough_data'])
        for k in ('average', 'std_dev', 'variation_coefficient', 'rating', 'best', 'worst'):
            self.assertIsNone(d[k])

    def test_mean_zero_no_division_by_zero(self):
        self.encounter([(0, 5)] * 5, tag=1)
        self.encounter([(0, 5)] * 5, tag=2)
        d = self.client.get(self.url()).json()
        self.assertEqual(d['average'], 0.0)
        self.assertIsNone(d['variation_coefficient'])
        self.assertIsNone(d['rating'])

    def test_404_unknown_phase1_and_no_event(self):
        self.assertEqual(self.client.get('/api/public/teams/999999/result-profile').status_code, 404)
        self.ev.phase = GEPLANT
        self.ev.save()
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        loose = self.make_mannschaft(self.make_verein(name='Lose', identifier='lose'))
        self.assertEqual(self.client.get(self.url(loose)).status_code, 404)
