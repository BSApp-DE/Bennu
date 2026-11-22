"""Tests für DruckvorlageController (CRUD + duplizieren), Druckdaten-Scaffold (Issue #74, WP1),
die Rückennummern- (Issue #75, WP2), Lizenzen- (Issue #76, WP3), Setzliste- (Issue #77, WP4),
Bogenkontrollliste- (Issue #78, WP5), Meldezettel- (Issue #79, WP6) und Schusszettel-
Merge-Daten-Endpoints (Issue #81, WP8)."""
import json

from tests_base import BaseAPITestCase
from wettkampf.models import DruckVorlage, Mannschaftsmitglied, Match, VeranstaltungDruckVorlage
from wettkampf.print_views import _lizenznummer as _expected_lizenznummer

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

        r = self.get(DRUCKVORLAGEN_URL, user=self.ligaleiter, document_type='urkunde')
        self.assertEqual(r.status_code, 200)
        names = {v['name'] for v in r.json()}
        self.assertEqual(names, {'Urkunde'})

    def test_ausrichter_can_list_public_only(self):
        self._create(name='Privat-Ligaleiter', owner=self.ligaleiter)
        public = self._create(name='Öffentlich', owner=self.ligaleiter,
                              sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH)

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
            'name': 'Neue Vorlage', 'document_type': 'rueckennummern', 'template_json': _template(),
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(DruckVorlage.objects.filter(name='Neue Vorlage', owner=self.ligaleiter).exists())

    def test_create_forbidden_for_ausrichter(self):
        r = self.post_json(DRUCKVORLAGEN_URL, {
            'name': 'Neue Vorlage', 'document_type': 'rueckennummern', 'template_json': _template(),
        }, user=self.ausrichter)
        self.assertEqual(r.status_code, 403)

    def test_create_invalid_dokument_typ(self):
        r = self.post_json(DRUCKVORLAGEN_URL, {
            'name': 'X', 'document_type': 'unbekannt', 'template_json': _template(),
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

    def test_duplizieren_forbidden_ohne_add_druckvorlage(self):
        # Ausrichter hat nur view_druckvorlage (wie Sportleiter) — Duplizieren erzeugt einen
        # neuen eigenen Datensatz und ist damit fachlich ein "Anlegen", das beiden Rollen
        # verwehrt bleibt (Issue #94).
        vorlage = self._create(owner=self.staff, ist_standard=True, sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH)
        r = self.post_json(f'{DRUCKVORLAGEN_URL}/{vorlage.id}/duplizieren', {}, user=self.ausrichter)
        self.assertEqual(r.status_code, 403)


class DruckdatenScaffoldTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        veranstaltung = self.make_veranstaltung(ligaleiter=self.staff)
        self.wtag = self.make_wettkampftag(veranstaltung=veranstaltung)

    def test_scaffold_rejects_unknown_dokument_typ(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/ungueltiger-typ', user=self.staff)
        self.assertEqual(r.status_code, 400)

    def test_scaffold_unauthenticated(self):
        r = self.client.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/ungueltiger-typ')
        self.assertEqual(r.status_code, 401)


class RueckennummernDruckdatenTests(BaseAPITestCase):
    """Merge-Daten-Endpoints für Rückennummern, wettkampftag- und mannschafts-scoped (Issue #75, WP2)."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga(name='Testliga')
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff, sportjahr=2025)
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)

        self.verein_a = self.make_verein(name='Aachener SV')
        self.verein_b = self.make_verein(name='Bonner BSV')
        self.mann_a = self.make_mannschaft(verein=self.verein_a, veranstaltung=self.veranstaltung, sportjahr=2025)
        self.mann_b = self.make_mannschaft(verein=self.verein_b, veranstaltung=self.veranstaltung, sportjahr=2025,
                                           nummer=2)

        vm_a1 = self.make_mitglied(verein=self.verein_a, vorname='Anna', nachname='Adler')
        vm_a2 = self.make_mitglied(verein=self.verein_a, vorname='Bert', nachname='Berger')
        vm_b1 = self.make_mitglied(verein=self.verein_b, vorname='Clara', nachname='Cole')

        Mannschaftsmitglied.objects.create(mannschaft=self.mann_a, vereinsmitglied=vm_a1, rueckennummer=5)
        Mannschaftsmitglied.objects.create(mannschaft=self.mann_a, vereinsmitglied=vm_a2, rueckennummer=1)
        Mannschaftsmitglied.objects.create(mannschaft=self.mann_b, vereinsmitglied=vm_b1, rueckennummer=3)

    # ── Wettkampftag-scoped ───────────────────────────────────────────────────

    def test_wettkampftag_rueckennummern_fields_and_saison(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/rueckennummern', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 3)
        self.assertEqual(data[0]['saison'], '2025/2026')
        self.assertEqual(data[0]['liga_name'], 'Testliga')
        self.assertIn('vorname', data[0])
        self.assertIn('nachname', data[0])
        self.assertIn('verein_name', data[0])
        self.assertIn('rueckennummer', data[0])

    def test_wettkampftag_rueckennummern_enthaelt_mannschaftsname(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/rueckennummern', user=self.staff)
        for d in r.json():
            self.assertIn(d['verein_name'], d['mannschaft_name'])
        self.assertEqual(r.json()[0]['mannschaft_name'], f'Aachener SV {self.mann_a.nummer}')

    def test_wettkampftag_rueckennummern_sorted_by_verein_und_nummer(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/rueckennummern', user=self.staff)
        namen = [(d['verein_name'], d['rueckennummer']) for d in r.json()]
        self.assertEqual(namen, [
            ('Aachener SV', '1'), ('Aachener SV', '5'), ('Bonner BSV', '3'),
        ])

    def test_wettkampftag_rueckennummern_unauthenticated(self):
        r = self.client.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/rueckennummern')
        self.assertEqual(r.status_code, 401)

    def test_wettkampftag_rueckennummern_forbidden_without_permission(self):
        user = self.make_user('noright')
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/rueckennummern', user=user)
        self.assertEqual(r.status_code, 403)

    # ── Mannschaft-scoped ─────────────────────────────────────────────────────

    def test_mannschaft_rueckennummern_scoped_to_own_team(self):
        r = self.get(f'/api/mannschaften/{self.mann_a.id}/druckdaten/rueckennummern', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 2)
        self.assertTrue(all(d['verein_name'] == 'Aachener SV' for d in data))

    def test_mannschaft_rueckennummern_unmigrated_dokument_typ(self):
        r = self.get(f'/api/mannschaften/{self.mann_a.id}/druckdaten/setzliste', user=self.staff)
        self.assertEqual(r.status_code, 400)

    def test_mannschaft_rueckennummern_sportleiter_forbidden_for_other_verein(self):
        sportleiter = self.make_user('sportleiter')
        self.grant(sportleiter, 'manage_own_verein', 'change_mannschaft')
        self.verein_b.mitarbeiter.add(sportleiter)
        r = self.get(f'/api/mannschaften/{self.mann_a.id}/druckdaten/rueckennummern', user=sportleiter)
        self.assertEqual(r.status_code, 403)

    def test_mannschaft_rueckennummern_sportleiter_allowed_for_own_verein(self):
        sportleiter = self.make_user('sportleiter')
        self.grant(sportleiter, 'manage_own_verein', 'change_mannschaft')
        self.verein_a.mitarbeiter.add(sportleiter)
        r = self.get(f'/api/mannschaften/{self.mann_a.id}/druckdaten/rueckennummern', user=sportleiter)
        self.assertEqual(r.status_code, 200)


class LizenzenDruckdatenTests(BaseAPITestCase):
    """Merge-Daten-Endpoints für Lizenzen, wettkampftag- und mannschafts-scoped (Issue #76, WP3)."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga(name='Testliga')
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff, sportjahr=2025)
        self.wtag1 = self.make_wettkampftag(veranstaltung=self.veranstaltung, tag=1)
        self.wtag2 = self.make_wettkampftag(veranstaltung=self.veranstaltung, tag=2)

        self.verein_a = self.make_verein(name='Aachener SV')
        self.verein_b = self.make_verein(name='Bonner BSV')
        self.mann_a = self.make_mannschaft(verein=self.verein_a, veranstaltung=self.veranstaltung, sportjahr=2025)
        self.mann_b = self.make_mannschaft(
            verein=self.verein_b, veranstaltung=self.veranstaltung, sportjahr=2025, nummer=2
        )

        vm_a1 = self.make_mitglied(verein=self.verein_a, vorname='Anna', nachname='Adler')
        vm_a2 = self.make_mitglied(verein=self.verein_a, vorname='Bert', nachname='Berger')
        vm_b1 = self.make_mitglied(verein=self.verein_b, vorname='Clara', nachname='Cole')

        Mannschaftsmitglied.objects.create(mannschaft=self.mann_a, vereinsmitglied=vm_a1, rueckennummer=5)
        Mannschaftsmitglied.objects.create(mannschaft=self.mann_a, vereinsmitglied=vm_a2, rueckennummer=1)
        Mannschaftsmitglied.objects.create(mannschaft=self.mann_b, vereinsmitglied=vm_b1, rueckennummer=3)

    # ── Wettkampftag-scoped ───────────────────────────────────────────────────

    def test_wettkampftag_lizenzen_fields(self):
        r = self.get(f'/api/wettkampftage/{self.wtag1.id}/druckdaten/lizenzen', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 3)
        d0 = data[0]
        for key in (
                'vorname', 'nachname', 'verein_name', 'mannschaft_name', 'rueckennummer',
                'lizenznummer', 'liga_name', 'liga_logo_b64', 'sportjahr', 'wettkampftage',
        ):
            self.assertIn(key, d0)
        self.assertEqual(d0['liga_name'], 'Testliga')
        self.assertEqual(d0['sportjahr'], 2025)

    def test_wettkampftag_lizenzen_sorted_by_verein_und_nummer(self):
        r = self.get(f'/api/wettkampftage/{self.wtag1.id}/druckdaten/lizenzen', user=self.staff)
        namen = [(d['verein_name'], d['rueckennummer']) for d in r.json()]
        self.assertEqual(namen, [
            ('Aachener SV', '1'), ('Aachener SV', '5'), ('Bonner BSV', '3'),
        ])

    def test_wettkampftag_lizenzen_lizenznummer_matches_existing_formula(self):
        r = self.get(f'/api/wettkampftage/{self.wtag1.id}/druckdaten/lizenzen', user=self.staff)
        data = r.json()
        row = next(d for d in data if d['verein_name'] == 'Aachener SV' and d['rueckennummer'] == '5')
        expected = _expected_lizenznummer(self.liga.id, self.veranstaltung.id, self.mann_a.id, 5)
        self.assertEqual(row['lizenznummer'], expected)

    def test_wettkampftag_lizenzen_wettkampftage_table_has_one_row_per_wettkampftag(self):
        r = self.get(f'/api/wettkampftage/{self.wtag1.id}/druckdaten/lizenzen', user=self.staff)
        rows = json.loads(r.json()[0]['wettkampftage'])
        self.assertEqual(len(rows), 2)
        self.assertIn('1. Wettkampftag', rows[0][0])
        self.assertIn('2. Wettkampftag', rows[1][0])

    def test_wettkampftag_lizenzen_unauthenticated(self):
        r = self.client.get(f'/api/wettkampftage/{self.wtag1.id}/druckdaten/lizenzen')
        self.assertEqual(r.status_code, 401)

    def test_wettkampftag_lizenzen_forbidden_without_permission(self):
        user = self.make_user('noright')
        r = self.get(f'/api/wettkampftage/{self.wtag1.id}/druckdaten/lizenzen', user=user)
        self.assertEqual(r.status_code, 403)

    # ── Mannschaft-scoped ─────────────────────────────────────────────────────

    def test_mannschaft_lizenzen_scoped_to_own_team(self):
        r = self.get(f'/api/mannschaften/{self.mann_a.id}/druckdaten/lizenzen', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 2)
        self.assertTrue(all(d['verein_name'] == 'Aachener SV' for d in data))

    def test_mannschaft_lizenzen_ohne_veranstaltung_conflict(self):
        mann_ohne = self.make_mannschaft(verein=self.verein_a, veranstaltung=None, sportjahr=2025, nummer=3)
        r = self.get(f'/api/mannschaften/{mann_ohne.id}/druckdaten/lizenzen', user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_mannschaft_lizenzen_sportleiter_forbidden_for_other_verein(self):
        sportleiter = self.make_user('sportleiter')
        self.grant(sportleiter, 'manage_own_verein', 'change_mannschaft')
        self.verein_b.mitarbeiter.add(sportleiter)
        r = self.get(f'/api/mannschaften/{self.mann_a.id}/druckdaten/lizenzen', user=sportleiter)
        self.assertEqual(r.status_code, 403)

    def test_mannschaft_lizenzen_sportleiter_allowed_for_own_verein(self):
        sportleiter = self.make_user('sportleiter')
        self.grant(sportleiter, 'manage_own_verein', 'change_mannschaft')
        self.verein_a.mitarbeiter.add(sportleiter)
        r = self.get(f'/api/mannschaften/{self.mann_a.id}/druckdaten/lizenzen', user=sportleiter)
        self.assertEqual(r.status_code, 200)


class SetzlisteDruckdatenTests(BaseAPITestCase):
    """Merge-Daten-Endpoint für die Setzliste, wettkampftag-scoped (Issue #77, WP4)."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga(name='Testliga')
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff, sportjahr=2025)
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)

        self.verein_a = self.make_verein(name='Aachener SV')
        self.verein_b = self.make_verein(name='Bonner BSV')
        self.mann_a = self.make_mannschaft(verein=self.verein_a, veranstaltung=self.veranstaltung, sportjahr=2025)
        self.mann_b = self.make_mannschaft(verein=self.verein_b, veranstaltung=self.veranstaltung, sportjahr=2025,
                                           nummer=2)

        # Runde 1: Verein A auf Scheibe 1, Verein B auf Scheibe 2 — Runde 2: getauscht
        Match.objects.create(wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_a, scheibennummer=1)
        Match.objects.create(wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_b, scheibennummer=2)
        Match.objects.create(wettkampftag=self.wtag, nr=2, begegnung=1, mannschaft=self.mann_b, scheibennummer=1)
        Match.objects.create(wettkampftag=self.wtag, nr=2, begegnung=1, mannschaft=self.mann_a, scheibennummer=2)

    def test_wettkampftag_setzliste_fields(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/setzliste', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        d0 = data[0]
        for key in (
                'liga_name', 'veranstaltung_name', 'wettkampftag_tag', 'wettkampftag_datum',
                'wettkampftag_uhrzeit', 'wettkampftag_ort', 'print_date', 'tabelle',
        ):
            self.assertIn(key, d0)
        self.assertEqual(d0['liga_name'], 'Testliga')

    def test_wettkampftag_setzliste_tabelle_has_one_row_per_runde(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/setzliste', user=self.staff)
        tabelle = json.loads(r.json()[0]['tabelle'])
        self.assertEqual(len(tabelle), 2)
        self.assertEqual(tabelle[0][0], '1')
        self.assertEqual(tabelle[1][0], '2')
        self.assertIn('Aachener SV', tabelle[0][1])
        self.assertIn('Bonner BSV', tabelle[0][1])
        # überzählige Bahnen-Spalten (max. 4 Paare) bleiben leer
        self.assertEqual(tabelle[0][2:], ['', '', ''])

    def test_wettkampftag_setzliste_unauthenticated(self):
        r = self.client.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/setzliste')
        self.assertEqual(r.status_code, 401)

    def test_wettkampftag_setzliste_forbidden_without_permission(self):
        user = self.make_user('noright')
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/setzliste', user=user)
        self.assertEqual(r.status_code, 403)

    def test_mannschaft_scoped_setzliste_not_supported(self):
        r = self.get(f'/api/mannschaften/{self.mann_a.id}/druckdaten/setzliste', user=self.staff)
        self.assertEqual(r.status_code, 400)


class BogenkontrolllisteDruckdatenTests(BaseAPITestCase):
    """Merge-Daten-Endpoint für die Bogenkontrollliste, wettkampftag-scoped (Issue #78, WP5)."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga(name='Testliga')
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff, sportjahr=2025)
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)

        self.verein_a = self.make_verein(name='Aachener SV')
        self.verein_b = self.make_verein(name='Bonner BSV')
        self.mann_a = self.make_mannschaft(verein=self.verein_a, veranstaltung=self.veranstaltung, sportjahr=2025)
        self.mann_b = self.make_mannschaft(verein=self.verein_b, veranstaltung=self.veranstaltung, sportjahr=2025,
                                           nummer=2)

        vm_a1 = self.make_mitglied(verein=self.verein_a, vorname='Anna', nachname='Adler')
        vm_a2 = self.make_mitglied(verein=self.verein_a, vorname='Bert', nachname='Berger')
        Mannschaftsmitglied.objects.create(mannschaft=self.mann_a, vereinsmitglied=vm_a1, rueckennummer=1)
        Mannschaftsmitglied.objects.create(mannschaft=self.mann_a, vereinsmitglied=vm_a2, rueckennummer=3)

        Match.objects.create(wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_a, scheibennummer=1)
        Match.objects.create(wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_b, scheibennummer=2)
        Match.objects.create(wettkampftag=self.wtag, nr=2, begegnung=1, mannschaft=self.mann_b, scheibennummer=1)
        Match.objects.create(wettkampftag=self.wtag, nr=2, begegnung=1, mannschaft=self.mann_a, scheibennummer=2)

    def test_wettkampftag_bogenkontrollliste_one_page_for_up_to_four_teams(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/bogenkontrollliste', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        seite = data[0]
        self.assertEqual(seite['team1_name'], 'Aachener SV 1')
        self.assertEqual(seite['team2_name'], 'Bonner BSV 2')

    def test_wettkampftag_bogenkontrollliste_fields(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/bogenkontrollliste', user=self.staff)
        seite = r.json()[0]
        for key in (
                'liga_name', 'veranstaltung_name', 'wettkampftag_tag', 'wettkampftag_datum',
                'wettkampftag_ort', 'print_date', 'match_numbers',
                'team1_name', 'team1_verein_name', 'team1_naechste_freie_rueckennummer', 'team1_tabelle',
        ):
            self.assertIn(key, seite)
        self.assertEqual(seite['team1_verein_name'], 'Aachener SV')
        self.assertEqual(seite['team1_naechste_freie_rueckennummer'], 4)
        self.assertEqual(seite['match_numbers'], [1, 2])

    def test_wettkampftag_bogenkontrollliste_tabelle_hat_mitglieder_plus_nachmeldezeile(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/bogenkontrollliste', user=self.staff)
        seite = r.json()[0]
        tabelle = json.loads(seite['team1_tabelle'])
        self.assertEqual(len(tabelle), 3)
        self.assertEqual([row[0] for row in tabelle], ['1', '3', '4'])
        self.assertEqual([row[1] for row in tabelle], ['Anna Adler', 'Bert Berger', ''])
        self.assertEqual(len(tabelle[0]), 12)

    def test_wettkampftag_bogenkontrollliste_team_ohne_mitglieder_hat_nur_nachmeldezeile(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/bogenkontrollliste', user=self.staff)
        seite = r.json()[0]
        self.assertEqual(seite['team2_naechste_freie_rueckennummer'], 1)
        tabelle = json.loads(seite['team2_tabelle'])
        self.assertEqual(tabelle, [['1', '', *([''] * 10)]])

    def test_wettkampftag_bogenkontrollliste_unused_slots_sind_leer(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/bogenkontrollliste', user=self.staff)
        seite = r.json()[0]
        for slot in (3, 4):
            self.assertEqual(seite[f'team{slot}_name'], '')
            self.assertEqual(seite[f'team{slot}_verein_name'], '')
            self.assertIsNone(seite[f'team{slot}_naechste_freie_rueckennummer'])
            self.assertEqual(json.loads(seite[f'team{slot}_tabelle']), [])

    def test_wettkampftag_bogenkontrollliste_fuenftes_team_startet_zweite_seite(self):
        verein_c = self.make_verein(name='Chemnitzer SC')
        self.make_mannschaft(verein=verein_c, veranstaltung=self.veranstaltung, sportjahr=2025, nummer=3)
        verein_d = self.make_verein(name='Dresdner SV')
        self.make_mannschaft(verein=verein_d, veranstaltung=self.veranstaltung, sportjahr=2025, nummer=4)
        verein_e = self.make_verein(name='Erfurter BSV')
        self.make_mannschaft(verein=verein_e, veranstaltung=self.veranstaltung, sportjahr=2025, nummer=5)

        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/bogenkontrollliste', user=self.staff)
        data = r.json()
        self.assertEqual(len(data), 2)
        self.assertEqual(data[1]['team1_name'], 'Erfurter BSV 5')
        self.assertEqual(data[1]['team2_name'], '')

    def test_wettkampftag_bogenkontrollliste_unauthenticated(self):
        r = self.client.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/bogenkontrollliste')
        self.assertEqual(r.status_code, 401)

    def test_wettkampftag_bogenkontrollliste_forbidden_without_permission(self):
        user = self.make_user('noright')
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/bogenkontrollliste', user=user)
        self.assertEqual(r.status_code, 403)

    def test_mannschaft_scoped_bogenkontrollliste_not_supported(self):
        r = self.get(f'/api/mannschaften/{self.mann_a.id}/druckdaten/bogenkontrollliste', user=self.staff)
        self.assertEqual(r.status_code, 400)


class MeldezettelDruckdatenTests(BaseAPITestCase):
    """Merge-Daten-Endpoint für den Meldezettel, wettkampftag-scoped (Issue #79, WP6)."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga(name='Testliga')
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff, sportjahr=2025)
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)

        self.verein_a = self.make_verein(name='Aachener SV')
        self.verein_b = self.make_verein(name='Bonner BSV')
        self.mann_a = self.make_mannschaft(verein=self.verein_a, veranstaltung=self.veranstaltung, sportjahr=2025)
        self.mann_b = self.make_mannschaft(verein=self.verein_b, veranstaltung=self.veranstaltung, sportjahr=2025,
                                           nummer=2)

        vm_a1 = self.make_mitglied(verein=self.verein_a, vorname='Anna', nachname='Adler')
        vm_a2 = self.make_mitglied(verein=self.verein_a, vorname='Bert', nachname='Berger')
        vm_a3 = self.make_mitglied(verein=self.verein_a, vorname='Clara', nachname='Cole')
        Mannschaftsmitglied.objects.create(mannschaft=self.mann_a, vereinsmitglied=vm_a1, rueckennummer=1)
        Mannschaftsmitglied.objects.create(mannschaft=self.mann_a, vereinsmitglied=vm_a2, rueckennummer=2)
        Mannschaftsmitglied.objects.create(mannschaft=self.mann_a, vereinsmitglied=vm_a3, rueckennummer=3)

        # Runde 1: A (Scheibe 1) gegen B (Scheibe 2) — Runde 2: getauscht
        Match.objects.create(wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_a, scheibennummer=1)
        Match.objects.create(wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_b, scheibennummer=2)
        Match.objects.create(wettkampftag=self.wtag, nr=2, begegnung=1, mannschaft=self.mann_b, scheibennummer=1)
        Match.objects.create(wettkampftag=self.wtag, nr=2, begegnung=1, mannschaft=self.mann_a, scheibennummer=2)

    def test_wettkampftag_meldezettel_one_record_per_team(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/meldezettel', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 2)
        namen = {d['team_name'] for d in data}
        self.assertEqual(namen, {'Aachener SV 1', 'Bonner BSV 2'})

    def test_wettkampftag_meldezettel_fields(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/meldezettel', user=self.staff)
        data = r.json()
        team_a = next(d for d in data if d['team_name'] == 'Aachener SV 1')
        for key in (
                'liga_name', 'wettkampftag_tag', 'wettkampftag_datum', 'wettkampftag_ort',
                'ausrichter_name', 'verein_name', 'schuetzen_col1', 'schuetzen_col2',
                'schuetzen_anzahl', 'match1_nr', 'match1_scheibe', 'match1_gegner_name',
        ):
            self.assertIn(key, team_a)
        self.assertEqual(team_a['verein_name'], 'Aachener SV')
        self.assertEqual(team_a['schuetzen_anzahl'], 3)

    def test_wettkampftag_meldezettel_schuetzen_zweispaltig_aufgeteilt(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/meldezettel', user=self.staff)
        data = r.json()
        team_a = next(d for d in data if d['team_name'] == 'Aachener SV 1')
        # mid = (3+1)//2 = 2 → col1 hat 2, col2 hat 1
        self.assertEqual(team_a['schuetzen_col1'].count('\n'), 1)
        self.assertIn('Anna Adler', team_a['schuetzen_col1'])
        self.assertIn('Bert Berger', team_a['schuetzen_col1'])
        self.assertEqual(team_a['schuetzen_col2'], '3  Clara Cole')

    def test_wettkampftag_meldezettel_matches_sortiert_und_gegner(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/meldezettel', user=self.staff)
        data = r.json()
        team_a = next(d for d in data if d['team_name'] == 'Aachener SV 1')
        self.assertEqual(team_a['match1_nr'], '1')
        self.assertEqual(team_a['match1_scheibe'], '1')
        self.assertEqual(team_a['match1_gegner_name'], 'Bonner BSV 2')
        self.assertEqual(team_a['match2_nr'], '2')
        self.assertEqual(team_a['match2_scheibe'], '2')
        self.assertEqual(team_a['match2_gegner_name'], 'Bonner BSV 2')
        # unbenutzte Match-Slots bleiben leer
        self.assertEqual(team_a['match3_nr'], '')
        self.assertEqual(team_a['match7_nr'], '')

    def test_wettkampftag_meldezettel_unauthenticated(self):
        r = self.client.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/meldezettel')
        self.assertEqual(r.status_code, 401)

    def test_wettkampftag_meldezettel_forbidden_without_permission(self):
        user = self.make_user('noright')
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/meldezettel', user=user)
        self.assertEqual(r.status_code, 403)

    def test_mannschaft_scoped_meldezettel_not_supported(self):
        r = self.get(f'/api/mannschaften/{self.mann_a.id}/druckdaten/meldezettel', user=self.staff)
        self.assertEqual(r.status_code, 400)


class SchusszettelDruckdatenTests(BaseAPITestCase):
    """Merge-Daten-Endpoint für den Schusszettel, wettkampftag-scoped (Issue #81, WP8)."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff, sportjahr=2025)
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)
        self.verein_a = self.make_verein(name='Aachener SV')
        self.verein_b = self.make_verein(name='Bonner BSV')
        self.mann_a = self.make_mannschaft(verein=self.verein_a, veranstaltung=self.veranstaltung, sportjahr=2025)
        self.mann_b = self.make_mannschaft(verein=self.verein_b, veranstaltung=self.veranstaltung, sportjahr=2025,
                                           nummer=2)
        Match.objects.create(wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_a, scheibennummer=1)
        Match.objects.create(wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_b, scheibennummer=2)

    def test_wettkampftag_schusszettel_fields(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/schusszettel', user=self.staff)
        self.assertEqual(r.status_code, 200)
        seite = r.json()[0]
        for key in (
                'wettkampftag_tag', 'veranstaltung_name', 'erste_team_name', 'erste_heim_name', 'erste_gast_name',
                'erste_nr', 'erste_scheibennummer', 'erste_stechen_hinweis',
                'erste_schuetzen_tabelle', 'erste_ringabzug_tabelle', 'erste_score_summary_tabelle',
                'erste_summe_satz1', 'erste_summe_satz5',
                'erste_qr_base64', 'zweite_heim_name',
        ):
            self.assertIn(key, seite)

    def test_wettkampftag_schusszettel_unauthenticated(self):
        r = self.client.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/schusszettel')
        self.assertEqual(r.status_code, 401)

    def test_wettkampftag_schusszettel_forbidden_without_permission(self):
        user = self.make_user('noright')
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/schusszettel', user=user)
        self.assertEqual(r.status_code, 403)

    def test_mannschaft_scoped_schusszettel_not_supported(self):
        r = self.get(f'/api/mannschaften/{self.mann_a.id}/druckdaten/schusszettel', user=self.staff)
        self.assertEqual(r.status_code, 400)


class UrkundeDruckdatenTests(BaseAPITestCase):
    """Merge-Daten-Endpoint für den Urkundendruck, wettkampftag-scoped (Issue #82, WP9)."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff, sportjahr=2025)
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)
        self.verein_a = self.make_verein(name='Aachener SV')
        self.verein_b = self.make_verein(name='Bonner BSV')
        self.mann_a = self.make_mannschaft(verein=self.verein_a, veranstaltung=self.veranstaltung, sportjahr=2025)
        self.mann_b = self.make_mannschaft(verein=self.verein_b, veranstaltung=self.veranstaltung, sportjahr=2025,
                                           nummer=2)
        m1 = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_a, scheibennummer=1,
            matchpunkte=2, satzpunkte=6,
        )
        m2 = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_b, scheibennummer=2,
            matchpunkte=0, satzpunkte=2,
        )

    def test_urkunde_ein_datensatz_pro_mannschaft(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/urkunde', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 2)
        self.assertEqual({row['mannschaft_name'] for row in data}, {'Aachener SV 1', 'Bonner BSV 2'})

    def test_urkunde_platzierung_und_felder(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/urkunde', user=self.staff)
        data = {row['mannschaft_name']: row for row in r.json()}
        erster = data['Aachener SV 1']
        self.assertEqual(erster['platzierung'], 1)
        self.assertEqual(erster['matchpunkte'], 2)
        self.assertEqual(erster['satzpunkte_netto'], 4)
        self.assertEqual(erster['verein_name'], 'Aachener SV')
        self.assertEqual(erster['saison'], '2025/2026')
        self.assertEqual(data['Bonner BSV 2']['platzierung'], 2)
        for key in (
                'liga_name', 'sportjahr', 'wettkampftag_datum', 'wettkampftag_ort',
                'ausrichter_name', 'liga_logo_b64',
        ):
            self.assertIn(key, erster)

    def test_urkunde_unauthenticated(self):
        r = self.client.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/urkunde')
        self.assertEqual(r.status_code, 401)

    def test_urkunde_forbidden_ohne_druckvorlage_permission(self):
        # Simuliert eine Sportleiter-artige Berechtigung: view_wettkampftag (besteht die generische
        # Prüfung), aber kein view_druckvorlage (WP9 verlangt eine engere Einschränkung als die
        # übrigen Dokumente — Sportleiter dürfen keine Urkunden auswählen/drucken).
        user = self.make_user('sportleiter_artig')
        self.grant(user, 'view_wettkampftag')
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/urkunde', user=user)
        self.assertEqual(r.status_code, 403)

    def test_urkunde_erlaubt_mit_druckvorlage_permission(self):
        user = self.make_user('ausrichter_artig')
        self.grant(user, 'view_wettkampftag', 'view_druckvorlage')
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/urkunde', user=user)
        self.assertEqual(r.status_code, 200)


class StandardVorlageScopeResolutionTests(BaseAPITestCase):
    """`GET /druckvorlagen?scope_type=...&scope_id=...`: Sportleiter/Ausrichter bekommen nur die
    aufgelöste Einzel-Vorlage (Veranstaltungs-Override oder globaler ist_standard-Fallback),
    Ligaleiter/Admin behalten die volle Auswahl (Issue #95)."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.ligaleiter = self.make_user('ligaleiter')
        self.grant(self.ligaleiter, 'view_druckvorlage', 'change_druckvorlage')
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff, sportjahr=2025)
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)
        self.verein_a = self.make_verein(name='Aachener SV')
        self.verein_b = self.make_verein(name='Bonner BSV')
        self.mann_a = self.make_mannschaft(
            verein=self.verein_a, veranstaltung=self.veranstaltung, sportjahr=2025
        )

        self.global_standard = DruckVorlage.objects.create(
            name='Globaler Standard', dokument_typ=DruckVorlage.DokumentTyp.RUECKENNUMMERN,
            owner=None, sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH,
            template_json=_template(), ist_standard=True,
        )
        self.override = DruckVorlage.objects.create(
            name='Veranstaltungs-Override', dokument_typ=DruckVorlage.DokumentTyp.RUECKENNUMMERN,
            owner=self.ligaleiter, template_json=_template(),
        )
        self.andere_vorlage = DruckVorlage.objects.create(
            name='Weitere Vorlage', dokument_typ=DruckVorlage.DokumentTyp.RUECKENNUMMERN,
            owner=self.ligaleiter, sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH,
            template_json=_template(),
        )

    def _make_sportleiter(self, verein):
        sportleiter = self.make_user('sportleiter')
        self.grant(sportleiter, 'manage_own_verein', 'view_druckvorlage')
        verein.mitarbeiter.add(sportleiter)
        return sportleiter

    def _make_ausrichter(self):
        ausrichter = self.make_user('ausrichter')
        self.grant(ausrichter, 'run_wettkampftag', 'view_wettkampftag', 'view_druckvorlage')
        return ausrichter

    def test_sportleiter_ohne_override_bekommt_globalen_standard(self):
        sportleiter = self._make_sportleiter(self.verein_a)
        r = self.get(
            DRUCKVORLAGEN_URL, user=sportleiter,
            document_type='rueckennummern', scope_type='mannschaft', scope_id=self.mann_a.id,
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['id'], self.global_standard.id)

    def test_sportleiter_mit_override_bekommt_veranstaltungs_vorlage(self):
        VeranstaltungDruckVorlage.objects.create(
            veranstaltung=self.veranstaltung, dokument_typ='rueckennummern', vorlage=self.override,
        )
        sportleiter = self._make_sportleiter(self.verein_a)
        r = self.get(
            DRUCKVORLAGEN_URL, user=sportleiter,
            document_type='rueckennummern', scope_type='mannschaft', scope_id=self.mann_a.id,
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['id'], self.override.id)

    def test_sportleiter_fremder_verein_forbidden(self):
        sportleiter = self._make_sportleiter(self.verein_b)
        r = self.get(
            DRUCKVORLAGEN_URL, user=sportleiter,
            document_type='rueckennummern', scope_type='mannschaft', scope_id=self.mann_a.id,
        )
        self.assertEqual(r.status_code, 403)

    def test_ausrichter_mit_override_wettkampftag_scope(self):
        VeranstaltungDruckVorlage.objects.create(
            veranstaltung=self.veranstaltung, dokument_typ='rueckennummern', vorlage=self.override,
        )
        ausrichter = self._make_ausrichter()
        r = self.get(
            DRUCKVORLAGEN_URL, user=ausrichter,
            document_type='rueckennummern', scope_type='wettkampftag', scope_id=self.wtag.id,
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['id'], self.override.id)

    def test_ligaleiter_behaelt_volle_auswahl_trotz_scope(self):
        VeranstaltungDruckVorlage.objects.create(
            veranstaltung=self.veranstaltung, dokument_typ='rueckennummern', vorlage=self.override,
        )
        r = self.get(
            DRUCKVORLAGEN_URL, user=self.ligaleiter,
            document_type='rueckennummern', scope_type='wettkampftag', scope_id=self.wtag.id,
        )
        self.assertEqual(r.status_code, 200)
        ids = {v['id'] for v in r.json()}
        self.assertEqual(ids, {self.global_standard.id, self.override.id, self.andere_vorlage.id})

    def test_ohne_override_und_ohne_globalen_standard_leere_liste(self):
        self.global_standard.delete()
        sportleiter = self._make_sportleiter(self.verein_a)
        r = self.get(
            DRUCKVORLAGEN_URL, user=sportleiter,
            document_type='rueckennummern', scope_type='mannschaft', scope_id=self.mann_a.id,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])
