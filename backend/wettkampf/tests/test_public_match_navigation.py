"""Tests für previous_match_id / next_match_id in `GET /api/public/matches/{match_id}`."""
from tests_base import BaseAPITestCase

from wettkampf.models import Liga, Match, Veranstaltung


class MatchNavigationTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        ev = self.make_veranstaltung(
            liga=self.make_liga(modus=Liga.Modus.SATZSYSTEM), phase=Veranstaltung.Phase.LAUFEND
        )
        self.day = self.make_wettkampftag(ev)
        other_day = self.make_wettkampftag(ev, tag=2)
        teams = [
            self.make_mannschaft(self.make_verein(name=f'V{i}', identifier=f'v{i}-{ev.id}'), ev, nummer=1)
            for i in range(4)
        ]
        # Reihenfolge nach (nr, begegnung): (1,1) (1,2) (2,1) — bewusst nicht in ID-Reihenfolge angelegt
        self.homes = {}
        for nr, beg, a, b in [(2, 1, 0, 1), (1, 2, 2, 3), (1, 1, 0, 1)]:
            self.homes[(nr, beg)] = Match.objects.create(
                wettkampftag=self.day, nr=nr, begegnung=beg, mannschaft=teams[a], scheibennummer=2 * beg - 1)
            Match.objects.create(
                wettkampftag=self.day, nr=nr, begegnung=beg, mannschaft=teams[b], scheibennummer=2 * beg)
        # fremder Wettkampftag darf die Nachbarn nicht beeinflussen
        Match.objects.create(wettkampftag=other_day, nr=1, begegnung=1, mannschaft=teams[0], scheibennummer=1)
        Match.objects.create(wettkampftag=other_day, nr=1, begegnung=1, mannschaft=teams[1], scheibennummer=2)

    def detail(self, match):
        r = self.client.get(f'/api/public/matches/{match.id}')
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def test_first_pairing_has_only_next(self):
        d = self.detail(self.homes[(1, 1)])
        self.assertIsNone(d['previous_match_id'])
        self.assertEqual(d['next_match_id'], self.homes[(1, 2)].id)

    def test_middle_pairing_has_both(self):
        d = self.detail(self.homes[(1, 2)])
        self.assertEqual(d['previous_match_id'], self.homes[(1, 1)].id)
        self.assertEqual(d['next_match_id'], self.homes[(2, 1)].id)

    def test_last_pairing_has_only_previous(self):
        d = self.detail(self.homes[(2, 1)])
        self.assertEqual(d['previous_match_id'], self.homes[(1, 2)].id)
        self.assertIsNone(d['next_match_id'])

    def test_calling_with_away_match_id_gives_same_neighbours(self):
        away = Match.objects.get(wettkampftag=self.day, nr=1, begegnung=2, scheibennummer=4)
        d = self.detail(away)
        self.assertEqual(d['match_id'], self.homes[(1, 2)].id)
        self.assertEqual(d['previous_match_id'], self.homes[(1, 1)].id)
        self.assertEqual(d['next_match_id'], self.homes[(2, 1)].id)
