"""Tests für Issue #115: Ligaleiter darf nur sich selbst als Verantwortlichen/Ligaleiter eintragen."""

from tests_base import BaseAPITestCase
from wettkampf.models import Liga, Veranstaltung

LIGEN_URL = '/api/ligen'
VERANSTALTUNGEN_URL = '/api/veranstaltungen'


class LigaVerantwortlicherRestrictionTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.disziplin = self.make_disziplin()
        self.ligaleiter = self.make_user('ligaleiter1')
        self.ligaleiter = self.grant(self.ligaleiter, 'change_liga', 'add_liga')
        # Bestehende Liga mit verantwortlicher=ligaleiter, damit ligaleiter_region_ids()
        # die Region des Tests enthält (Voraussetzung für den bereits bestehenden Region-Check).
        self.bestandsliga = Liga.objects.create(
            name='Bestand', region=self.region, disziplin=self.disziplin, verantwortlicher=self.ligaleiter,
        )
        self.anderer_user = self.make_user('anderer')

    def test_create_liga_fremder_verantwortlicher_verboten(self):
        r = self.post_json(LIGEN_URL, {
            'name': 'Neue Liga',
            'region_id': self.region.id,
            'disziplin_id': self.disziplin.id,
            'verantwortlicher_id': self.anderer_user.id,
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_create_liga_sich_selbst_erlaubt(self):
        r = self.post_json(LIGEN_URL, {
            'name': 'Neue Liga',
            'region_id': self.region.id,
            'disziplin_id': self.disziplin.id,
            'verantwortlicher_id': self.ligaleiter.id,
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_create_liga_ohne_verantwortlicher_erlaubt(self):
        r = self.post_json(LIGEN_URL, {
            'name': 'Neue Liga',
            'region_id': self.region.id,
            'disziplin_id': self.disziplin.id,
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_update_liga_fremder_verantwortlicher_verboten(self):
        r = self.patch_json(
            f'{LIGEN_URL}/{self.bestandsliga.id}',
            {'verantwortlicher_id': self.anderer_user.id},
            user=self.ligaleiter,
        )
        self.assertEqual(r.status_code, 403)

    def test_update_liga_sich_selbst_erlaubt(self):
        r = self.patch_json(
            f'{LIGEN_URL}/{self.bestandsliga.id}',
            {'verantwortlicher_id': self.ligaleiter.id},
            user=self.ligaleiter,
        )
        self.assertEqual(r.status_code, 200)

    def test_admin_bleibt_uneingeschraenkt(self):
        staff = self.make_staff()
        r = self.post_json(LIGEN_URL, {
            'name': 'Admin-Liga',
            'region_id': self.region.id,
            'disziplin_id': self.disziplin.id,
            'verantwortlicher_id': self.anderer_user.id,
        }, user=staff)
        self.assertEqual(r.status_code, 200)


class VeranstaltungLigaleiterRestrictionTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.ligaleiter = self.make_user('ligaleiter2')
        self.ligaleiter = self.grant(
            self.ligaleiter, 'change_liga', 'add_veranstaltung', 'change_veranstaltung',
        )
        self.liga = self.make_liga()
        self.anderer_user = self.make_user('anderer2')
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.ligaleiter, sportjahr=2025)

    def test_create_veranstaltung_fremder_ligaleiter_verboten(self):
        r = self.post_json(VERANSTALTUNGEN_URL, {
            'name': 'Neue Veranstaltung',
            'sportjahr': 2026,
            'liga_id': self.liga.id,
            'ligaleiter_id': self.anderer_user.id,
            'meldedeadline': '2026-06-01',
            'groesse': 4,
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_create_veranstaltung_sich_selbst_erlaubt(self):
        r = self.post_json(VERANSTALTUNGEN_URL, {
            'name': 'Neue Veranstaltung',
            'sportjahr': 2026,
            'liga_id': self.liga.id,
            'ligaleiter_id': self.ligaleiter.id,
            'meldedeadline': '2026-06-01',
            'groesse': 4,
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_update_veranstaltung_fremder_ligaleiter_verboten(self):
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'ligaleiter_id': self.anderer_user.id},
            user=self.ligaleiter,
        )
        self.assertEqual(r.status_code, 403)

    def test_update_veranstaltung_sich_selbst_erlaubt(self):
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'ligaleiter_id': self.ligaleiter.id},
            user=self.ligaleiter,
        )
        self.assertEqual(r.status_code, 200)

    def test_admin_bleibt_uneingeschraenkt(self):
        staff = self.make_staff()
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'ligaleiter_id': self.anderer_user.id},
            user=staff,
        )
        self.assertEqual(r.status_code, 200)
