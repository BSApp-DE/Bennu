"""Tests für `POST /api/mannschaften/{id}/aufstellungsvergleich` (Issue #198)."""
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext

from tests_base import BaseAPITestCase
from wettkampf.models import Mannschaft, Mannschaftsmitglied, Match, Passe, Veranstaltung

LAUFEND = Veranstaltung.Phase.LAUFEND


class AufstellungsvergleichTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.ev = self.make_veranstaltung(phase=LAUFEND)
        self.day = self.make_wettkampftag(self.ev)
        self.nr = 0
        self.team, self.mms = self.make_team('Eigen', 1, 5)
        self.opp, self.opp_mms = self.make_team('Gegner', 2, 3)
        # Kader: 0,1,2 stark (9er), 3,4 schwach (5er)
        for mm, ring in zip(self.mms, (9, 9, 9, 5, 5)):
            self.history(self.team, mm, ring)
        self.staff = self.make_staff()
        self.sl = self.grant(self.make_user('sl'), 'manage_own_verein', 'view_mannschaft')
        self.sl.zugeordnete_vereine.add(self.team.verein)

    def make_team(self, name, nummer, size):
        team = self.make_mannschaft(
            self.make_verein(name=name, identifier=f'{name.lower()}{self.ev.id}'), self.ev, nummer=nummer,
        )
        mms = [
            Mannschaftsmitglied.objects.create(mannschaft=team, vereinsmitglied=self.make_mitglied(team.verein))
            for _ in range(size)
        ]
        return team, mms

    def history(self, team, mm, ring, passes=15):
        self.nr += 1
        m = Match.objects.create(wettkampftag=self.day, nr=self.nr, begegnung=1,
                                 mannschaft=team, scheibennummer=1)
        for lfd in range(1, passes + 1):
            Passe.objects.create(match=m, mannschaftsmitglied=mm, lfd_nr=lfd,
                                 ringzahl_pfeil1=ring, ringzahl_pfeil2=ring)

    def opponent_sets(self, ring_per_arrow, matches=2):
        """matches × 5 Sätze à Team-Summe 6*ring (eine Passe je Satz mit 2 Pfeilen genügt der Summe)."""
        for _ in range(matches):
            self.nr += 1
            m = Match.objects.create(wettkampftag=self.day, nr=self.nr, begegnung=1,
                                     mannschaft=self.opp, scheibennummer=1)
            for lfd in range(1, 6):
                for mm in self.opp_mms:
                    Passe.objects.create(match=m, mannschaftsmitglied=mm, lfd_nr=lfd,
                                         ringzahl_pfeil1=ring_per_arrow, ringzahl_pfeil2=ring_per_arrow)

    def url(self, team=None):
        return f'/api/mannschaften/{(team or self.team).id}/aufstellungsvergleich'

    def post(self, variants, opponent=None, user=None, team=None):
        body = {'variants': [[self.mms[i].id for i in v] for v in variants]}
        if opponent is not None:
            body['opponent_id'] = opponent.id
        return self.post_json(self.url(team), body, user=user or self.sl)

    def test_without_opponent(self):
        r = self.post([[0, 1, 2], [0, 3, 4]])
        self.assertEqual(r.status_code, 200, r.content)
        d = r.json()
        self.assertEqual(d['team_id'], self.team.id)
        self.assertIsNone(d['opponent_enough_data'])
        a, b = d['variants']
        self.assertEqual(a['set_average'], 54.0)  # 6 × 9
        self.assertEqual(a['set_std_dev'], 0.0)
        self.assertEqual(b['set_average'], 38.0)  # 2 × (9 + 5 + 5)
        self.assertEqual(a['data_basis'], 'shooters')
        self.assertIsNone(a['chances'])
        self.assertEqual(d['best_variant'], 0)

    def test_with_opponent_ranks_stronger_first(self):
        self.opponent_sets(7)  # Gegner: 10 Sätze à 42 (3 Schützen × 2 × 7)
        d = self.post([[0, 3, 4], [0, 1, 2]], opponent=self.opp).json()
        self.assertTrue(d['opponent_enough_data'])
        weak, strong = d['variants']
        self.assertEqual(strong['chances']['win'], 100.0)
        self.assertLess(weak['chances']['win'], 100.0)
        for v in d['variants']:
            c = v['chances']
            self.assertAlmostEqual(c['win'] + c['draw'] + c['loss'], 100.0, delta=0.15)
        self.assertEqual(strong['expected_set_points']['team'], 6.0)
        self.assertEqual(d['best_variant'], 1)

    def test_opponent_too_little_data(self):
        self.opponent_sets(7, matches=1)  # nur 5 Sätze
        d = self.post([[0, 1, 2]], opponent=self.opp).json()
        self.assertFalse(d['opponent_enough_data'])
        self.assertIsNone(d['variants'][0]['chances'])
        self.assertIsNone(d['variants'][0]['expected_set_points'])

    def test_pool_fallback_marks_data_basis(self):
        newcomer = Mannschaftsmitglied.objects.create(
            mannschaft=self.team, vereinsmitglied=self.make_mitglied(self.team.verein))
        r = self.post_json(self.url(), {'variants': [[self.mms[0].id, self.mms[1].id, newcomer.id]]},
                           user=self.sl)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['variants'][0]['data_basis'], 'mixed')

    def test_deterministic_and_nothing_persisted(self):
        before = (Passe.objects.count(), Match.objects.count())
        first = self.post([[0, 1, 2]]).json()
        cache.clear()
        self.assertEqual(self.post([[0, 1, 2]]).json(), first)
        self.assertEqual((Passe.objects.count(), Match.objects.count()), before)

    def test_constant_query_count(self):
        self.opponent_sets(7)
        self.post([[0, 1, 2]], opponent=self.opp)  # warm-up
        cache.clear()
        with CaptureQueriesContext(connection) as one:
            self.post([[0, 1, 2]], opponent=self.opp)
        cache.clear()
        with CaptureQueriesContext(connection) as three:
            self.post([[0, 1, 2], [0, 1, 3], [2, 3, 4]], opponent=self.opp)
        self.assertEqual(len(one), len(three))

    # --- RBAC / IDOR / Validierung ---------------------------------------------------------
    def test_unauthenticated(self):
        r = self.client.post(self.url(), {'variants': [[1, 2, 3]]}, content_type='application/json')
        self.assertEqual(r.status_code, 401)

    def test_staff_allowed(self):
        self.assertEqual(self.post([[0, 1, 2]], user=self.staff).status_code, 200)

    def test_foreign_verein_sportleiter_forbidden(self):
        other = self.grant(self.make_user('sl2'), 'manage_own_verein')
        other.zugeordnete_vereine.add(self.opp.verein)
        self.assertEqual(self.post([[0, 1, 2]], user=other).status_code, 403)

    def test_ligaleiter_and_ausrichter_forbidden(self):
        ll = self.grant(self.make_user('ll'), 'change_liga')
        aus = self.grant(self.make_user('aus'), 'run_wettkampftag')
        aus.zugeordnete_vereine.add(self.team.verein)
        self.assertEqual(self.post([[0, 1, 2]], user=ll).status_code, 403)
        self.assertEqual(self.post([[0, 1, 2]], user=aus).status_code, 403)

    def test_unknown_team_404(self):
        r = self.post_json('/api/mannschaften/999999/aufstellungsvergleich',
                           {'variants': [[1, 2, 3]]}, user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_member_of_other_team_400(self):
        r = self.post_json(self.url(), {'variants': [[self.mms[0].id, self.mms[1].id, self.opp_mms[0].id]]},
                           user=self.sl)
        self.assertEqual(r.status_code, 400)

    def test_duplicate_shooter_and_wrong_size_rejected(self):
        for variant in ([self.mms[0].id] * 3, [self.mms[0].id, self.mms[1].id]):
            r = self.post_json(self.url(), {'variants': [variant]}, user=self.sl)
            self.assertIn(r.status_code, (400, 422))

    def test_variant_count_bounds(self):
        ids = [m.id for m in self.mms[:3]]
        for variants in ([], [ids] * 4):
            r = self.post_json(self.url(), {'variants': variants}, user=self.sl)
            self.assertIn(r.status_code, (400, 422))

    def test_opponent_validation(self):
        other_ev = self.make_veranstaltung('Andere', liga=self.make_liga('X'), phase=LAUFEND)
        foreign = self.make_mannschaft(self.make_verein('Frem', identifier='frem'), other_ev)
        ids = [m.id for m in self.mms[:3]]
        r = self.post_json(self.url(), {'variants': [ids], 'opponent_id': self.team.id}, user=self.sl)
        self.assertEqual(r.status_code, 400)
        r = self.post_json(self.url(), {'variants': [ids], 'opponent_id': foreign.id}, user=self.sl)
        self.assertEqual(r.status_code, 404)
