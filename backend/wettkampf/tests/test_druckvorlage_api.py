"""Tests für DruckvorlageController (CRUD + duplizieren) und Druckdaten-Scaffold (Issue #74, WP1)."""
from tests_base import BaseAPITestCase
from wettkampf.models import DruckVorlage


DRUCKVORLAGEN_URL = '/api/druckvorlagen'


def _template(text='Platzhalter'):
    return {'basePdf': 'BLANK_PDF', 'schemas': [[{'name': 'feld1', 'type': 'text', 'content': text}]]}


class DruckvorlageCRUDTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.ligaleiter = self.make_user('ligaleiter')
        self.grant(
            self.ligaleiter, 'view_druckvorlage', 'add_druckvorlage', 'change_druckvorlage', 'delete_druckvorlage'
        )
        self.ausrichter = self.make_user('ausrichter')
        self.grant(self.ausrichter, 'view_druckvorlage')
        self.noright = self.make_user('noright')

    def _create(self, name='Vorlage', dokument_typ=DruckVorlage.DokumentTyp.RUECKENNUMMERN,
                sichtbarkeit=DruckVorlage.Sichtbarkeit.PRIVAT, owner=None, ist_standard=False):
        return DruckVorlage.objects.create(
            name=name, dokument_typ=dokument_typ, sichtbarkeit=sichtbarkeit,
            owner=owner or self.ligaleiter, template_json=_template(), ist_standard=ist_standard,
        )

    # ── List ──────────────────────────────────────────────────────────────────

    def test_list_forbidden_without_permission(self):
        r = self.get(DRUCKVORLAGEN_URL, user=self.noright)
        self.assertEqual(r.status_code, 403)

    def test_list_unauthenticated(self):
        r = self.client.get(DRUCKVORLAGEN_URL)
        self.assertEqual(r.status_code, 401)

    def test_list_shows_own_and_public_not_others_private(self):
        own = self._create(name='Eigene', owner=self.ligaleiter)
        public = self._create(name='Öffentlich', owner=self.staff, sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH)
        other_private = self._create(name='Fremd-Privat', owner=self.staff)

        r = self.get(DRUCKVORLAGEN_URL, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        names = {v['name'] for v in r.json()}
        self.assertIn(own.name, names)
        self.assertIn(public.name, names)
        self.assertNotIn(other_private.name, names)

    def test_list_filters_by_dokument_typ(self):
        self._create(name='Rueckennummern', dokument_typ=DruckVorlage.DokumentTyp.RUECKENNUMMERN)
        self._create(name='Urkunde', dokument_typ=DruckVorlage.DokumentTyp.URKUNDE)

        r = self.get(DRUCKVORLAGEN_URL, user=self.ligaleiter, dokument_typ='urkunde')
        self.assertEqual(r.status_code, 200)
        names = {v['name'] for v in r.json()}
        self.assertEqual(names, {'Urkunde'})

    def test_ausrichter_can_list_public_only(self):
        self._create(name='Privat-Ligaleiter', owner=self.ligaleiter)
        public = self._create(name='Öffentlich', owner=self.ligaleiter, sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH)

        r = self.get(DRUCKVORLAGEN_URL, user=self.ausrichter)
        self.assertEqual(r.status_code, 200)
        names = {v['name'] for v in r.json()}
        self.assertEqual(names, {public.name})

    # ── Get ───────────────────────────────────────────────────────────────────

    def test_get_own_private(self):
        vorlage = self._create(owner=self.ligaleiter)
        r = self.get(f'{DRUCKVORLAGEN_URL}/{vorlage.id}', user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_get_others_private_not_found(self):
        vorlage = self._create(owner=self.staff)
        r = self.get(f'{DRUCKVORLAGEN_URL}/{vorlage.id}', user=self.ligaleiter)
        self.assertEqual(r.status_code, 404)

    # ── Create ────────────────────────────────────────────────────────────────

    def test_create_by_ligaleiter(self):
        r = self.post_json(DRUCKVORLAGEN_URL, {
            'name': 'Neue Vorlage', 'dokument_typ': 'rueckennummern', 'template_json': _template(),
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(DruckVorlage.objects.filter(name='Neue Vorlage', owner=self.ligaleiter).exists())

    def test_create_forbidden_for_ausrichter(self):
        r = self.post_json(DRUCKVORLAGEN_URL, {
            'name': 'Neue Vorlage', 'dokument_typ': 'rueckennummern', 'template_json': _template(),
        }, user=self.ausrichter)
        self.assertEqual(r.status_code, 403)

    def test_create_invalid_dokument_typ(self):
        r = self.post_json(DRUCKVORLAGEN_URL, {
            'name': 'X', 'dokument_typ': 'unbekannt', 'template_json': _template(),
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 422)

    # ── Update ────────────────────────────────────────────────────────────────

    def test_update_own_vorlage(self):
        vorlage = self._create(owner=self.ligaleiter, name='Alt')
        r = self.patch_json(f'{DRUCKVORLAGEN_URL}/{vorlage.id}', {'name': 'Neu'}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        vorlage.refresh_from_db()
        self.assertEqual(vorlage.name, 'Neu')

    def test_update_others_vorlage_forbidden(self):
        vorlage = self._create(owner=self.staff, name='Alt')
        self.grant(self.staff, 'view_druckvorlage', 'change_druckvorlage')
        r = self.patch_json(f'{DRUCKVORLAGEN_URL}/{vorlage.id}', {'name': 'Neu'}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_update_standard_vorlage_conflict(self):
        vorlage = self._create(owner=self.ligaleiter, ist_standard=True)
        r = self.patch_json(f'{DRUCKVORLAGEN_URL}/{vorlage.id}', {'name': 'Neu'}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 409)

    def test_staff_can_update_any_vorlage(self):
        vorlage = self._create(owner=self.ligaleiter, name='Alt')
        r = self.patch_json(f'{DRUCKVORLAGEN_URL}/{vorlage.id}', {'name': 'Neu'}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    # ── Delete ────────────────────────────────────────────────────────────────

    def test_delete_own_vorlage(self):
        vorlage = self._create(owner=self.ligaleiter)
        r = self.delete(f'{DRUCKVORLAGEN_URL}/{vorlage.id}', user=self.ligaleiter)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(DruckVorlage.objects.filter(id=vorlage.id).exists())

    def test_delete_standard_vorlage_conflict(self):
        vorlage = self._create(owner=self.ligaleiter, ist_standard=True)
        r = self.delete(f'{DRUCKVORLAGEN_URL}/{vorlage.id}', user=self.ligaleiter)
        self.assertEqual(r.status_code, 409)
        self.assertTrue(DruckVorlage.objects.filter(id=vorlage.id).exists())

    def test_delete_forbidden_for_ausrichter(self):
        vorlage = self._create(owner=self.ligaleiter, sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH)
        r = self.delete(f'{DRUCKVORLAGEN_URL}/{vorlage.id}', user=self.ausrichter)
        self.assertEqual(r.status_code, 403)

    # ── Duplizieren ───────────────────────────────────────────────────────────

    def test_duplizieren_public_standard_vorlage(self):
        vorlage = self._create(owner=self.staff, ist_standard=True, sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH)
        r = self.post_json(f'{DRUCKVORLAGEN_URL}/{vorlage.id}/duplizieren', {}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        kopie = DruckVorlage.objects.get(id=r.json()['id'])
        self.assertEqual(kopie.owner, self.ligaleiter)
        self.assertFalse(kopie.ist_standard)
        self.assertEqual(kopie.sichtbarkeit, DruckVorlage.Sichtbarkeit.PRIVAT)
        self.assertEqual(kopie.template_json, vorlage.template_json)

    def test_duplizieren_others_private_not_found(self):
        vorlage = self._create(owner=self.staff)
        r = self.post_json(f'{DRUCKVORLAGEN_URL}/{vorlage.id}/duplizieren', {}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 404)


class DruckdatenScaffoldTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        veranstaltung = self.make_veranstaltung(ligaleiter=self.staff)
        self.wtag = self.make_wettkampftag(veranstaltung=veranstaltung)

    def test_scaffold_rejects_any_dokument_typ(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/rueckennummern', user=self.staff)
        self.assertEqual(r.status_code, 400)

    def test_scaffold_unauthenticated(self):
        r = self.client.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/rueckennummern')
        self.assertEqual(r.status_code, 401)
