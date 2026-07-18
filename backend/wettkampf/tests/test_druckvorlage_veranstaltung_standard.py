"""Tests für Issue #116: DruckModal-Default soll bei Ligaleiter/Admin die Veranstaltungs-
Standardvorlage bevorzugen (nicht nur den globalen ist_standard-Fallback), ohne die freie
Dropdown-Auswahl einzuschränken. `list_druckvorlagen` markiert dafür pro Vorlage zusätzlich
`ist_veranstaltung_standard`."""

from tests_base import BaseAPITestCase
from wettkampf.models import DruckVorlage, VeranstaltungDruckVorlage

DRUCKVORLAGEN_URL = '/api/druckvorlagen'


def _template():
    return {'basePdf': 'BLANK_PDF', 'schemas': [[{'name': 'feld1', 'type': 'text', 'content': 'x'}]]}


class DruckvorlageVeranstaltungStandardTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.ligaleiter = self.make_user('ligaleiter_vs')
        self.grant(self.ligaleiter, 'view_druckvorlage', 'change_druckvorlage', 'view_wettkampftag')
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.ligaleiter, sportjahr=2025)
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)

        self.global_standard = DruckVorlage.objects.create(
            name='Globaler Standard', dokument_typ=DruckVorlage.DokumentTyp.RUECKENNUMMERN,
            owner=None, sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH,
            template_json=_template(), ist_standard=True,
        )
        self.override = DruckVorlage.objects.create(
            name='Veranstaltungs-Override', dokument_typ=DruckVorlage.DokumentTyp.RUECKENNUMMERN,
            owner=self.ligaleiter, sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH,
            template_json=_template(),
        )

    def test_ohne_override_ist_globaler_standard_markiert(self):
        r = self.get(
            DRUCKVORLAGEN_URL, user=self.ligaleiter,
            dokument_typ='rueckennummern', scope_type='wettkampftag', scope_id=self.wtag.id,
        )
        self.assertEqual(r.status_code, 200)
        data = {v['id']: v for v in r.json()}
        self.assertTrue(data[self.global_standard.id]['ist_veranstaltung_standard'])
        self.assertFalse(data[self.override.id]['ist_veranstaltung_standard'])

    def test_mit_override_ist_override_markiert_statt_globalem_standard(self):
        VeranstaltungDruckVorlage.objects.create(
            veranstaltung=self.veranstaltung, dokument_typ='rueckennummern', vorlage=self.override,
        )
        r = self.get(
            DRUCKVORLAGEN_URL, user=self.ligaleiter,
            dokument_typ='rueckennummern', scope_type='wettkampftag', scope_id=self.wtag.id,
        )
        self.assertEqual(r.status_code, 200)
        data = {v['id']: v for v in r.json()}
        self.assertTrue(data[self.override.id]['ist_veranstaltung_standard'])
        self.assertFalse(data[self.global_standard.id]['ist_veranstaltung_standard'])
        # Volle Auswahl bleibt erhalten (Issue #95 unverändert) — beide Vorlagen weiterhin gelistet.
        self.assertEqual(set(data.keys()), {self.global_standard.id, self.override.id})

    def test_ohne_scope_ist_feld_ueberall_false(self):
        """Der bestehende Admin-Konfigurationsdialog (Standardvorlagen je Veranstaltung, Issue #95)
        ruft die Liste ohne scope_type/scope_id auf — das neue Feld darf dort nichts beeinflussen."""
        r = self.get(DRUCKVORLAGEN_URL, user=self.ligaleiter, dokument_typ='rueckennummern')
        self.assertEqual(r.status_code, 200)
        for row in r.json():
            self.assertFalse(row['ist_veranstaltung_standard'])

    def test_ungueltiger_scope_bricht_liste_nicht(self):
        """Ein nicht auflösbarer Scope (z.B. gelöschter Wettkampftag) darf die volle Liste nicht
        mit einem Fehler blockieren — das Feld bleibt dann einfach überall False."""
        r = self.get(
            DRUCKVORLAGEN_URL, user=self.ligaleiter,
            dokument_typ='rueckennummern', scope_type='wettkampftag', scope_id=999999,
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 2)
        for row in data:
            self.assertFalse(row['ist_veranstaltung_standard'])
