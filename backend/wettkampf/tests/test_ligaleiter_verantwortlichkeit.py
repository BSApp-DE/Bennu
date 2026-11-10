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
            # Bug #133: Ligaleiter-Ligen brauchen eine übergeordnete Liga.
            uebergeordnete_liga=Liga.objects.create(
                name='Wurzel', region=self.region, disziplin=self.disziplin,
            ),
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
            'uebergeordnete_liga_id': self.bestandsliga.id,
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_create_liga_ohne_verantwortlicher_erlaubt(self):
        r = self.post_json(LIGEN_URL, {
            'name': 'Neue Liga',
            'region_id': self.region.id,
            'disziplin_id': self.disziplin.id,
            'uebergeordnete_liga_id': self.bestandsliga.id,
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


class VeranstaltungLigaScopingTests(BaseAPITestCase):
    """Issue #8: Veranstaltung.ligaleiter-Feld entfernt — Autorisierung läuft nur noch über
    Liga-Scoping (Liga.verantwortlicher/co_verantwortliche via verwaltete_liga_ids()). Ersetzt
    die alte VeranstaltungLigaleiterRestrictionTests-Klasse (Freigabe Auftraggeber 2026-08-08)."""

    def setUp(self):
        super().setUp()
        self.ligaleiter = self.make_user('ligaleiter2')
        self.ligaleiter = self.grant(self.ligaleiter, 'change_liga', 'add_veranstaltung')
        self.liga = self.make_liga()
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()
        self.fremde_liga = self.make_liga(name='Fremde Liga')
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, sportjahr=2025)

    def test_create_veranstaltung_fremde_liga_verboten(self):
        r = self.post_json(VERANSTALTUNGEN_URL, {
            'name': 'Neue Veranstaltung',
            'sportjahr': 2026,
            'liga_id': self.fremde_liga.id,
            'meldedeadline': '2026-06-01',
            'groesse': 4,
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_create_veranstaltung_eigene_liga_erlaubt(self):
        r = self.post_json(VERANSTALTUNGEN_URL, {
            'name': 'Neue Veranstaltung',
            'sportjahr': 2026,
            'liga_id': self.liga.id,
            'meldedeadline': '2026-06-01',
            'groesse': 4,
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_update_veranstaltung_fremder_ligaleiter_verboten(self):
        fremder = self.make_user('fremder_ligaleiter')
        self.grant(fremder, 'change_liga')
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'name': 'Versuch'},
            user=fremder,
        )
        self.assertEqual(r.status_code, 403)

    def test_update_veranstaltung_eigene_liga_erlaubt(self):
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'name': 'Geändert'},
            user=self.ligaleiter,
        )
        self.assertEqual(r.status_code, 200)

    def test_co_ligaleiter_darf_veranstaltung_bearbeiten(self):
        co = self.make_user('co_ligaleiter2')
        self.grant(co, 'change_liga')
        self.liga.co_verantwortliche.add(co)
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'name': 'Von Co-Ligaleiter geändert'},
            user=co,
        )
        self.assertEqual(r.status_code, 200)

    def test_admin_bleibt_uneingeschraenkt(self):
        staff = self.make_staff()
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'name': 'Admin-Änderung'},
            user=staff,
        )
        self.assertEqual(r.status_code, 200)
