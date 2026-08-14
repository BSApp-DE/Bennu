"""Tests für Issue #13: Veranstaltungs-scoped Druckdaten-Endpoint (Fundament für die
Startgeld-Abrechnung und Mannschaftsschilder, Issue #14/#15). Reine Infrastruktur — kein
`dokument_typ` ist diesem Scope bislang zugeordnet, daher liefert der Endpoint für jeden
gültigen `dokument_typ` aktuell 400 ("Unbekanntes Dokument")."""
from tests_base import BaseAPITestCase
from wettkampf.models import DruckVorlage, VeranstaltungDruckVorlage

VERANSTALTUNGEN_URL = '/api/veranstaltungen'
DRUCKVORLAGEN_URL = '/api/druckvorlagen'


def _template():
    return {'basePdf': 'BLANK_PDF', 'schemas': [[{'name': 'feld1', 'type': 'text', 'content': 'x'}]]}


class VeranstaltungDruckdatenScopeTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.ligaleiter = self.grant(self.make_user('ll_druckdaten'), 'change_liga')
        self.liga = self.make_liga()
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, sportjahr=2025)

        self.fremder_ligaleiter = self.grant(self.make_user('fremder_ll'), 'change_liga')

        self.sportleiter = self.make_user('sportleiter_druckdaten')
        self.grant(self.sportleiter, 'manage_own_verein')

        self.ausrichter = self.make_user('ausrichter_druckdaten')
        self.grant(self.ausrichter, 'run_wettkampftag')

    def test_ligaleiter_own_liga_gets_400_for_known_but_unhandled_dokument_typ(self):
        r = self.get(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/druckdaten/rueckennummern', user=self.ligaleiter,
        )
        self.assertEqual(r.status_code, 400)

    def test_staff_gets_400_for_known_but_unhandled_dokument_typ(self):
        r = self.get(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/druckdaten/rueckennummern', user=self.staff,
        )
        self.assertEqual(r.status_code, 400)

    def test_fremder_ligaleiter_forbidden(self):
        r = self.get(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/druckdaten/rueckennummern',
            user=self.fremder_ligaleiter,
        )
        self.assertEqual(r.status_code, 403)

    def test_sportleiter_forbidden(self):
        r = self.get(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/druckdaten/rueckennummern', user=self.sportleiter,
        )
        self.assertEqual(r.status_code, 403)

    def test_ausrichter_forbidden(self):
        r = self.get(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/druckdaten/rueckennummern', user=self.ausrichter,
        )
        self.assertEqual(r.status_code, 403)

    def test_unknown_veranstaltung_404(self):
        r = self.get(f'{VERANSTALTUNGEN_URL}/999999/druckdaten/rueckennummern', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_unmigrierter_dokument_typ_400(self):
        r = self.get(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/druckdaten/irgendwas', user=self.staff,
        )
        self.assertEqual(r.status_code, 400)


class VeranstaltungScopeVorlagenResolutionTests(BaseAPITestCase):
    """`/api/druckvorlagen?scope_type=veranstaltung&...` löst den neuen Scope korrekt auf
    (Standardvorlage + Berechtigungen), analog zu den bestehenden mannschaft/wettkampftag-Tests
    in test_druckvorlage_veranstaltung_standard.py."""

    def setUp(self):
        super().setUp()
        self.ligaleiter = self.make_user('ll_vorlagen_scope')
        self.grant(self.ligaleiter, 'view_druckvorlage', 'change_druckvorlage', 'change_liga')
        self.liga = self.make_liga()
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, sportjahr=2025)

        self.standard = DruckVorlage.objects.create(
            name='Globaler Standard', dokument_typ=DruckVorlage.DokumentTyp.RUECKENNUMMERN,
            owner=None, sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH,
            template_json=_template(), ist_standard=True,
        )

    def test_scope_veranstaltung_liefert_standard_fuer_eigenen_ligaleiter(self):
        r = self.get(
            DRUCKVORLAGEN_URL, user=self.ligaleiter,
            dokument_typ='rueckennummern', scope_type='veranstaltung', scope_id=self.veranstaltung.id,
        )
        self.assertEqual(r.status_code, 200)
        data = {v['id']: v for v in r.json()}
        self.assertTrue(data[self.standard.id]['ist_veranstaltung_standard'])

    def test_veranstaltungs_override_hat_vorrang(self):
        override = DruckVorlage.objects.create(
            name='Override', dokument_typ=DruckVorlage.DokumentTyp.RUECKENNUMMERN,
            owner=self.ligaleiter, sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH,
            template_json=_template(),
        )
        VeranstaltungDruckVorlage.objects.create(
            veranstaltung=self.veranstaltung, dokument_typ='rueckennummern', vorlage=override,
        )
        r = self.get(
            DRUCKVORLAGEN_URL, user=self.ligaleiter,
            dokument_typ='rueckennummern', scope_type='veranstaltung', scope_id=self.veranstaltung.id,
        )
        self.assertEqual(r.status_code, 200)
        data = {v['id']: v for v in r.json()}
        self.assertTrue(data[override.id]['ist_veranstaltung_standard'])
        self.assertFalse(data[self.standard.id]['ist_veranstaltung_standard'])

    def test_ungueltige_veranstaltung_bricht_liste_nicht(self):
        r = self.get(
            DRUCKVORLAGEN_URL, user=self.ligaleiter,
            dokument_typ='rueckennummern', scope_type='veranstaltung', scope_id=999999,
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        self.assertFalse(data[0]['ist_veranstaltung_standard'])
