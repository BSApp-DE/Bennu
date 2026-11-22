"""Integration-Tests für Wettkampf-API-Endpunkte."""

from tests_base import BaseAPITestCase
from wettkampf.models import (
    Disziplin, DruckVorlage, Liga, Veranstaltung, VeranstaltungDruckVorlage, Wettkampftag, Mannschaft,
    Match,
)

DISZIPLINEN_URL = '/api/disziplinen'
LIGEN_URL = '/api/ligen'
VERANSTALTUNGEN_URL = '/api/veranstaltungen'
WETTKAMPFTAGE_URL = '/api/wettkampftage'
MANNSCHAFTEN_URL = '/api/mannschaften'


class DisziplinTests(BaseAPITestCase):

    def test_list_disziplinen_authenticated(self):
        staff = self.make_staff()
        Disziplin.objects.get_or_create(name='Recurve')
        r = self.get(DISZIPLINEN_URL, user=staff)
        self.assertEqual(r.status_code, 200)
        self.assertIsInstance(r.json(), list)

    def test_list_disziplinen_unauthenticated(self):
        r = self.get(DISZIPLINEN_URL)
        self.assertEqual(r.status_code, 401)


class LigaCRUDTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.disziplin = self.make_disziplin()

    def _liga_data(self, name='Testliga'):
        return {
            'name': name,
            'region_id': self.region.id,
            'discipline_id': self.disziplin.id,
            'description': '',
        }

    def test_list_ligen_staff(self):
        self.make_liga(region=self.region, disziplin=self.disziplin, name='Liga A')
        r = self.get(LIGEN_URL, user=self.staff)
        self.assertEqual(r.status_code, 200)
        names = [l['name'] for l in r.json()]
        self.assertIn('Liga A', names)

    def test_list_ligen_forbidden(self):
        user = self.make_user('noright')
        r = self.get(LIGEN_URL, user=user)
        self.assertEqual(r.status_code, 403)

    def test_create_liga(self):
        r = self.post_json(LIGEN_URL, self._liga_data(), user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Liga.objects.filter(name='Testliga').exists())

    def test_create_liga_forbidden(self):
        user = self.make_user('noright')
        r = self.post_json(LIGEN_URL, self._liga_data(), user=user)
        self.assertEqual(r.status_code, 403)

    def test_get_liga(self):
        liga = self.make_liga(region=self.region, disziplin=self.disziplin)
        r = self.get(f'{LIGEN_URL}/{liga.id}', user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['id'], liga.id)

    def test_get_liga_not_found(self):
        r = self.get(f'{LIGEN_URL}/999999', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_update_liga(self):
        liga = self.make_liga(region=self.region, disziplin=self.disziplin, name='Alt')
        r = self.patch_json(f'{LIGEN_URL}/{liga.id}', {'name': 'Neu'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        liga.refresh_from_db()
        self.assertEqual(liga.name, 'Neu')

    def test_update_liga_modus_without_veranstaltungen(self):
        liga = self.make_liga(region=self.region, disziplin=self.disziplin, name='Modus-Liga')
        r = self.patch_json(f'{LIGEN_URL}/{liga.id}', {'mode': 2}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        liga.refresh_from_db()
        self.assertEqual(liga.modus, 2)
        self.assertFalse(r.json()['has_events'])

    def test_update_liga_modus_with_veranstaltungen_forbidden(self):
        liga = self.make_liga(region=self.region, disziplin=self.disziplin, name='Modus-Liga-2')
        self.make_veranstaltung(liga=liga, ligaleiter=self.staff)
        r = self.patch_json(f'{LIGEN_URL}/{liga.id}', {'mode': 2}, user=self.staff)
        self.assertEqual(r.status_code, 409)
        liga.refresh_from_db()
        self.assertEqual(liga.modus, 1)

    def test_update_liga_modus_same_value_with_veranstaltungen_ok(self):
        liga = self.make_liga(region=self.region, disziplin=self.disziplin, name='Modus-Liga-3')
        self.make_veranstaltung(liga=liga, ligaleiter=self.staff)
        r = self.patch_json(f'{LIGEN_URL}/{liga.id}', {'mode': 1, 'name': 'Umbenannt'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        liga.refresh_from_db()
        self.assertEqual(liga.name, 'Umbenannt')
        self.assertTrue(r.json()['has_events'])

    def test_delete_liga(self):
        liga = self.make_liga(region=self.region, disziplin=self.disziplin, name='ToDelete')
        r = self.delete(f'{LIGEN_URL}/{liga.id}', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(Liga.objects.filter(name='ToDelete').exists())

    def test_create_liga_with_beschreibung_sanitized(self):
        data = self._liga_data()
        data['description'] = '<script>alert(1)</script><p>Text</p>'
        r = self.post_json(LIGEN_URL, data, user=self.staff)
        self.assertEqual(r.status_code, 200)
        liga = Liga.objects.get(name='Testliga')
        self.assertNotIn('<script>', liga.beschreibung)
        self.assertIn('<p>', liga.beschreibung)


class VeranstaltungCRUDTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga()
        self.ligaleiter = self.make_user('ll', 'Testpass123!')

    def _data(self, sportjahr=2025, groesse=4):
        return {
            'name': 'Testveranstaltung',
            'sport_year': sportjahr,
            'league_id': self.liga.id,
            'ligaleiter_id': self.ligaleiter.id,
            'registration_deadline': '2025-06-01',
            'size': groesse,
        }

    def test_list_veranstaltungen_staff(self):
        self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff)
        r = self.get(VERANSTALTUNGEN_URL, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_list_veranstaltungen_excludes_abgeschlossen_by_default(self):
        self.make_veranstaltung(
            'Laufend', liga=self.liga, ligaleiter=self.staff,
            phase=Veranstaltung.Phase.LAUFEND,
        )
        self.make_veranstaltung(
            'Abgeschlossen', liga=self.liga, ligaleiter=self.staff, sportjahr=2024,
            phase=Veranstaltung.Phase.ABGESCHLOSSEN,
        )
        r = self.get(VERANSTALTUNGEN_URL, user=self.staff)
        self.assertEqual(r.status_code, 200)
        names = [v['name'] for v in r.json()]
        self.assertIn('Laufend', names)
        self.assertNotIn('Abgeschlossen', names)

    def test_list_veranstaltungen_include_abgeschlossen(self):
        self.make_veranstaltung(
            'Abgeschlossen', liga=self.liga, ligaleiter=self.staff,
            phase=Veranstaltung.Phase.ABGESCHLOSSEN,
        )
        r = self.get(f'{VERANSTALTUNGEN_URL}?include_completed=true', user=self.staff)
        self.assertEqual(r.status_code, 200)
        names = [v['name'] for v in r.json()]
        self.assertIn('Abgeschlossen', names)

    def test_list_sportjahre_excludes_abgeschlossen_by_default(self):
        self.make_veranstaltung(
            liga=self.liga, ligaleiter=self.staff, sportjahr=2024,
            phase=Veranstaltung.Phase.ABGESCHLOSSEN,
        )
        self.make_veranstaltung(
            liga=self.liga, ligaleiter=self.staff, sportjahr=2025,
            phase=Veranstaltung.Phase.LAUFEND,
        )
        r = self.get(f'{VERANSTALTUNGEN_URL}/sportjahre', user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [2025])

    def test_list_sportjahre_include_abgeschlossen(self):
        self.make_veranstaltung(
            liga=self.liga, ligaleiter=self.staff, sportjahr=2024,
            phase=Veranstaltung.Phase.ABGESCHLOSSEN,
        )
        r = self.get(
            f'{VERANSTALTUNGEN_URL}/sportjahre?include_completed=true', user=self.staff
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [2024])

    def test_create_veranstaltung(self):
        r = self.post_json(VERANSTALTUNGEN_URL, self._data(), user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Veranstaltung.objects.filter(name='Testveranstaltung').exists())

    def test_create_veranstaltung_duplicate_liga_year(self):
        self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff, sportjahr=2025)
        r = self.post_json(VERANSTALTUNGEN_URL, self._data(sportjahr=2025), user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_update_veranstaltung_name(self):
        v = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff)
        r = self.patch_json(f'{VERANSTALTUNGEN_URL}/{v.id}', {'name': 'Geändert'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        v.refresh_from_db()
        self.assertEqual(v.name, 'Geändert')

    def test_update_abgeschlossene_veranstaltung_forbidden(self):
        v = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff)
        v.phase = Veranstaltung.Phase.ABGESCHLOSSEN
        v.save()
        r = self.patch_json(f'{VERANSTALTUNGEN_URL}/{v.id}', {'name': 'Versuch'}, user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_delete_veranstaltung(self):
        v = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff)
        r = self.delete(f'{VERANSTALTUNGEN_URL}/{v.id}', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(Veranstaltung.objects.filter(pk=v.pk).exists())

    def test_get_sportjahre(self):
        self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff, sportjahr=2024)
        self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff, sportjahr=2023)
        r = self.get(f'{VERANSTALTUNGEN_URL}/sportjahre', user=self.staff)
        self.assertEqual(r.status_code, 200)
        jahre = r.json()
        self.assertIn(2024, jahre)

    def test_get_sportjahre_deduplicates_across_mehrere_veranstaltungen_pro_jahr(self):
        # Issue #140: Veranstaltung.Meta.ordering = ['-sportjahr', 'name'] floss
        # ohne order_by() vor distinct() zusätzlich in die SQL-DISTINCT-Klausel
        # ein - dedupliziert dann nur bei gleichem sportjahr UND name, nicht pro
        # sportjahr. Zwei Veranstaltungen mit demselben sportjahr, aber
        # unterschiedlichem Namen (verschiedene Liga wegen Unique-Constraint)
        # reproduzieren das zuverlässig.
        andere_liga = self.make_liga(name='Andere Liga')
        self.make_veranstaltung(
            'Veranstaltung A', liga=self.liga, ligaleiter=self.staff, sportjahr=2025,
        )
        self.make_veranstaltung(
            'Veranstaltung B', liga=andere_liga, ligaleiter=self.staff, sportjahr=2025,
        )
        r = self.get(f'{VERANSTALTUNGEN_URL}/sportjahre', user=self.staff)
        self.assertEqual(r.status_code, 200)
        jahre = r.json()
        self.assertEqual(jahre.count(2025), 1)

    def test_get_veranstaltung_not_found(self):
        r = self.get(f'{VERANSTALTUNGEN_URL}/999999', user=self.staff)
        self.assertEqual(r.status_code, 404)


def _template(text='Platzhalter'):
    return {'basePdf': 'BLANK_PDF', 'schemas': [[{'name': 'feld1', 'type': 'text', 'content': text}]]}


class VeranstaltungStandardVorlagenTests(BaseAPITestCase):
    """Veranstaltungsbezogene Standardvorlagen je Dokumenttyp (Issue #95)."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga()
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff)
        self.eigene_vorlage = DruckVorlage.objects.create(
            name='Eigene Rueckennummern', dokument_typ=DruckVorlage.DokumentTyp.RUECKENNUMMERN,
            owner=self.staff, template_json=_template(),
        )
        self.fremde_vorlage = DruckVorlage.objects.create(
            name='Fremde Lizenzen', dokument_typ=DruckVorlage.DokumentTyp.LIZENZEN,
            owner=self.make_user('anderer'), template_json=_template(),
        )

    def test_set_standard_vorlage(self):
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'default_templates': {'rueckennummern': self.eigene_vorlage.id}},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()['default_templates']
        self.assertEqual(
            [(sv['document_type'], sv['template_id']) for sv in data],
            [('rueckennummern', self.eigene_vorlage.id)],
        )

    def test_replace_standard_vorlage_removes_old_entry(self):
        andere_vorlage = DruckVorlage.objects.create(
            name='Andere Rueckennummern', dokument_typ=DruckVorlage.DokumentTyp.RUECKENNUMMERN,
            owner=self.staff, template_json=_template(),
        )
        VeranstaltungDruckVorlage.objects.create(
            veranstaltung=self.veranstaltung, dokument_typ='rueckennummern', vorlage=self.eigene_vorlage,
        )
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'default_templates': {'rueckennummern': andere_vorlage.id}},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            VeranstaltungDruckVorlage.objects.filter(
                veranstaltung=self.veranstaltung, dokument_typ='rueckennummern'
            ).count(),
            1,
        )
        self.assertEqual(
            VeranstaltungDruckVorlage.objects.get(
                veranstaltung=self.veranstaltung, dokument_typ='rueckennummern'
            ).vorlage_id,
            andere_vorlage.id,
        )

    def test_clear_standard_vorlage_with_null(self):
        VeranstaltungDruckVorlage.objects.create(
            veranstaltung=self.veranstaltung, dokument_typ='rueckennummern', vorlage=self.eigene_vorlage,
        )
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'default_templates': {'rueckennummern': None}},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['default_templates'], [])
        self.assertFalse(
            VeranstaltungDruckVorlage.objects.filter(veranstaltung=self.veranstaltung).exists()
        )

    def test_dokument_typ_mismatch_rejected(self):
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'default_templates': {'lizenzen': self.eigene_vorlage.id}},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 400)

    def test_invisible_vorlage_rejected(self):
        """Eine private Vorlage eines fremden Users darf nicht als Standard gesetzt werden (IDOR)."""
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'default_templates': {'lizenzen': self.fremde_vorlage.id}},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 404)

    def test_unknown_dokument_typ_key_rejected(self):
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
            {'default_templates': {'unbekannt': self.eigene_vorlage.id}},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 400)


class WettkampftagCRUDTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff)

    def _data(self, tag=1):
        return {
            'event_id': self.veranstaltung.id,
            'day_number': tag,
            'date': '2025-09-15',
            'street': 'Musterstr. 1',
            'postal_code': '80001',
            'location_name': 'München',
            'location_info': '',
            'start_time': '10:00',
        }

    def test_create_wettkampftag(self):
        r = self.post_json(WETTKAMPFTAGE_URL, self._data(), user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Wettkampftag.objects.filter(veranstaltung=self.veranstaltung, tag=1).exists())

    def test_create_duplicate_tag_rejected(self):
        self.make_wettkampftag(veranstaltung=self.veranstaltung, tag=1)
        r = self.post_json(WETTKAMPFTAGE_URL, self._data(tag=1), user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_create_in_abgeschlossener_veranstaltung_rejected(self):
        self.veranstaltung.phase = Veranstaltung.Phase.ABGESCHLOSSEN
        self.veranstaltung.save()
        r = self.post_json(WETTKAMPFTAGE_URL, self._data(), user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_get_wettkampftag(self):
        wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)
        r = self.get(f'{WETTKAMPFTAGE_URL}/{wtag.id}', user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['day_number'], wtag.tag)

    def test_list_wettkampftage_filtered(self):
        v2 = self.make_veranstaltung(ligaleiter=self.staff, sportjahr=2026)
        wtag1 = self.make_wettkampftag(veranstaltung=self.veranstaltung, tag=1)
        wtag2 = self.make_wettkampftag(veranstaltung=v2, tag=1)
        r = self.get(WETTKAMPFTAGE_URL, user=self.staff, event_id=self.veranstaltung.id)
        ids = [w['id'] for w in r.json()]
        self.assertIn(wtag1.id, ids)
        self.assertNotIn(wtag2.id, ids)

    def test_update_wettkampftag(self):
        wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)
        r = self.patch_json(f'{WETTKAMPFTAGE_URL}/{wtag.id}', {'location_name': 'Berlin'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        wtag.refresh_from_db()
        self.assertEqual(wtag.ortsname, 'Berlin')

    def test_delete_wettkampftag(self):
        wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)
        r = self.delete(f'{WETTKAMPFTAGE_URL}/{wtag.id}', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(Wettkampftag.objects.filter(pk=wtag.pk).exists())


class MannschaftTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region)
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff, groesse=4)

    def test_create_mannschaft(self):
        r = self.post_json(MANNSCHAFTEN_URL, {
            'club_id': self.verein.id,
            'sport_year': 2025,
            'discipline_id': self.make_disziplin().id,
        }, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Mannschaft.objects.filter(verein=self.verein, sportjahr=2025).exists())

    def test_list_mannschaften(self):
        self.make_mannschaft(verein=self.verein)
        r = self.get(MANNSCHAFTEN_URL, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertGreater(len(r.json()), 0)

    def test_assign_mannschaft(self):
        mannschaft = self.make_mannschaft(verein=self.verein, sportjahr=2025)
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{mannschaft.id}/assign',
            {'event_id': self.veranstaltung.id},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        mannschaft.refresh_from_db()
        self.assertEqual(mannschaft.veranstaltung_id, self.veranstaltung.id)

    def test_assign_mannschaft_wrong_sportjahr(self):
        mannschaft = self.make_mannschaft(verein=self.verein, sportjahr=2024)
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{mannschaft.id}/assign',
            {'event_id': self.veranstaltung.id},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 409)

    def test_assign_mannschaft_when_full(self):
        v2s = [self.make_verein(region=self.region, name=f'VF{i}', identifier=f'vf{i}') for i in range(4)]
        for v in v2s:
            m = self.make_mannschaft(verein=v, sportjahr=2025, veranstaltung=self.veranstaltung)
        # Veranstaltung ist jetzt voll (groesse=4)
        extra_verein = self.make_verein(region=self.region, name='Extra', identifier='extra')
        extra_m = self.make_mannschaft(verein=extra_verein, sportjahr=2025)
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{extra_m.id}/assign',
            {'event_id': self.veranstaltung.id},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 409)

    def test_assign_verein_twice_allowed(self):
        """Zweite Mannschaft desselben Vereins ist erlaubt (Warnung nur im Frontend)."""
        self.make_mannschaft(verein=self.verein, sportjahr=2025, veranstaltung=self.veranstaltung)
        m2 = self.make_mannschaft(verein=self.verein, sportjahr=2025)
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{m2.id}/assign',
            {'event_id': self.veranstaltung.id},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        m2.refresh_from_db()
        self.assertEqual(m2.veranstaltung_id, self.veranstaltung.id)

    def test_unassign_mannschaft(self):
        m = self.make_mannschaft(verein=self.verein, sportjahr=2025, veranstaltung=self.veranstaltung)
        r = self.post_json(f'{MANNSCHAFTEN_URL}/{m.id}/unassign', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        m.refresh_from_db()
        self.assertIsNone(m.veranstaltung)

    def test_delete_mannschaft_in_geplant(self):
        m = self.make_mannschaft(verein=self.verein, sportjahr=2025, veranstaltung=self.veranstaltung)
        r = self.delete(f'{MANNSCHAFTEN_URL}/{m.id}', user=self.staff)
        self.assertEqual(r.status_code, 204)

    def test_delete_mannschaft_in_laufend_rejected(self):
        self.veranstaltung.phase = Veranstaltung.Phase.LAUFEND
        self.veranstaltung.save()
        m = self.make_mannschaft(verein=self.verein, sportjahr=2025, veranstaltung=self.veranstaltung)
        r = self.delete(f'{MANNSCHAFTEN_URL}/{m.id}', user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_delete_mannschaft_sportleiter_fremder_verein_forbidden(self):
        """Issue #20 — Sportleiter darf nur Mannschaften des eigenen Vereins löschen (IDOR)."""
        sportleiter = self.make_user('sportleiter')
        self.grant(sportleiter, 'manage_own_verein', 'delete_mannschaft')
        fremder_verein = self.make_verein(region=self.region, name='Fremd', identifier='fremd1')
        m = self.make_mannschaft(verein=fremder_verein, sportjahr=2025)
        r = self.delete(f'{MANNSCHAFTEN_URL}/{m.id}', user=sportleiter)
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Mannschaft.objects.filter(id=m.id).exists())

    def test_delete_mannschaft_sportleiter_eigener_verein_erlaubt(self):
        sportleiter = self.make_user('sportleiter')
        self.grant(sportleiter, 'manage_own_verein', 'delete_mannschaft')
        self.verein.mitarbeiter.add(sportleiter)
        m = self.make_mannschaft(verein=self.verein, sportjahr=2025)
        r = self.delete(f'{MANNSCHAFTEN_URL}/{m.id}', user=sportleiter)
        self.assertEqual(r.status_code, 204)


class MannschaftListScopingTests(BaseAPITestCase):
    """Issue #31 — RBAC-Scoping-Fix für GET /api/mannschaften (IDOR)."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region_eigen = self.make_region('Eigene Region')
        self.region_fremd = self.make_region('Fremde Region')
        self.verein_eigen = self.make_verein(region=self.region_eigen, name='TV Eigen', identifier='tveigen')
        self.verein_fremd = self.make_verein(region=self.region_fremd, name='TV Fremd', identifier='tvfremd')
        self.mannschaft_eigen = self.make_mannschaft(verein=self.verein_eigen, sportjahr=2025)
        self.mannschaft_fremd = self.make_mannschaft(verein=self.verein_fremd, sportjahr=2025)

        self.liga = self.make_liga(region=self.region_eigen)
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, sportjahr=2025)
        self.mannschaft_veranstaltung = self.make_mannschaft(
            verein=self.verein_fremd, veranstaltung=self.veranstaltung, sportjahr=2025,
        )

    def test_sportleiter_ohne_filter_sieht_nur_eigene_vereine(self):
        sportleiter = self.grant(self.make_user('sportleiter_scope'), 'view_mannschaft', 'manage_own_verein')
        self.verein_eigen.mitarbeiter.add(sportleiter)
        r = self.get(MANNSCHAFTEN_URL, user=sportleiter)
        self.assertEqual(r.status_code, 200)
        verein_ids = {m['club_id'] for m in r.json()}
        self.assertIn(self.verein_eigen.id, verein_ids)
        self.assertNotIn(self.verein_fremd.id, verein_ids)

    def test_sportleiter_fremder_verein_id_forbidden(self):
        sportleiter = self.grant(self.make_user('sportleiter_scope2'), 'view_mannschaft', 'manage_own_verein')
        self.verein_eigen.mitarbeiter.add(sportleiter)
        r = self.get(MANNSCHAFTEN_URL, user=sportleiter, club_id=self.verein_fremd.id)
        self.assertEqual(r.status_code, 403)

    def test_ligaleiter_ohne_filter_sieht_nur_eigene_region(self):
        ligaleiter = self.grant(self.make_user('ligaleiter_scope'), 'view_mannschaft', 'change_liga')
        self.liga.verantwortlicher = ligaleiter
        self.liga.save()
        r = self.get(MANNSCHAFTEN_URL, user=ligaleiter)
        self.assertEqual(r.status_code, 200)
        verein_ids = {m['club_id'] for m in r.json()}
        self.assertIn(self.verein_eigen.id, verein_ids)
        self.assertNotIn(self.verein_fremd.id, verein_ids)

    def test_ligaleiter_fremder_verein_id_forbidden(self):
        ligaleiter = self.grant(self.make_user('ligaleiter_scope2'), 'view_mannschaft', 'change_liga')
        self.liga.verantwortlicher = ligaleiter
        self.liga.save()
        r = self.get(MANNSCHAFTEN_URL, user=ligaleiter, club_id=self.verein_fremd.id)
        self.assertEqual(r.status_code, 403)

    def test_ausrichter_ohne_filter_sieht_nur_eigene_vereine(self):
        ausrichter = self.grant(self.make_user('ausrichter_scope'), 'view_mannschaft', 'run_wettkampftag')
        self.verein_eigen.mitarbeiter.add(ausrichter)
        r = self.get(MANNSCHAFTEN_URL, user=ausrichter)
        self.assertEqual(r.status_code, 200)
        verein_ids = {m['club_id'] for m in r.json()}
        self.assertIn(self.verein_eigen.id, verein_ids)
        self.assertNotIn(self.verein_fremd.id, verein_ids)

    def test_veranstaltung_id_pfad_bleibt_fuer_alle_rollen_offen(self):
        # Fachlich öffentlicher Veranstaltungs-Kader — bewusst nicht gescoped (siehe Ticket).
        sportleiter = self.grant(self.make_user('sportleiter_scope3'), 'view_mannschaft')
        self.verein_eigen.mitarbeiter.add(sportleiter)
        r = self.get(MANNSCHAFTEN_URL, user=sportleiter, event_id=self.veranstaltung.id)
        self.assertEqual(r.status_code, 200)
        verein_ids = {m['club_id'] for m in r.json()}
        self.assertIn(self.verein_fremd.id, verein_ids)

    def test_staff_bleibt_unbeschraenkt(self):
        r = self.get(MANNSCHAFTEN_URL, user=self.staff)
        self.assertEqual(r.status_code, 200)
        verein_ids = {m['club_id'] for m in r.json()}
        self.assertIn(self.verein_eigen.id, verein_ids)
        self.assertIn(self.verein_fremd.id, verein_ids)


class SpielplanTests(BaseAPITestCase):
    """Tests für Spielplan-Erstellung und Schusszettel."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff, groesse=4)
        self.veranstaltung.phase = Veranstaltung.Phase.LAUFEND
        self.veranstaltung.save()
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)
        # 4 Mannschaften anlegen
        for i in range(4):
            v = self.make_verein(region=self.region, name=f'SP{i}', identifier=f'sp{i}')
            self.make_mannschaft(verein=v, sportjahr=2025, veranstaltung=self.veranstaltung, nummer=i + 1)

    def test_create_spielplan(self):
        r = self.post_json(f'/api/wettkampftage/{self.wtag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIsInstance(data, list)
        self.assertGreater(len(data), 0)

    def test_create_spielplan_wrong_phase(self):
        self.veranstaltung.phase = Veranstaltung.Phase.GEPLANT
        self.veranstaltung.save()
        r = self.post_json(f'/api/wettkampftage/{self.wtag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_get_spielplan(self):
        self.post_json(f'/api/wettkampftage/{self.wtag.id}/spielplan', {}, user=self.staff)
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/spielplan', user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_delete_spielplan(self):
        self.post_json(f'/api/wettkampftage/{self.wtag.id}/spielplan', {}, user=self.staff)
        r = self.delete(f'/api/wettkampftage/{self.wtag.id}/spielplan', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertEqual(Match.objects.filter(wettkampftag=self.wtag).count(), 0)

    def test_spielplan_match_count_4er(self):
        r = self.post_json(f'/api/wettkampftage/{self.wtag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        # 4er Spielplan hat 6 Runden × 2 Begegnungen = 12 Begegnungen pro Runde (aber 2 Matches/Begegnung)
        # Nach _SPIELPLAN_4: 6 Runden, je 2 Begegnungen → 12 Begegnungs-Paare → 24 Matches insgesamt
        total_matches = Match.objects.filter(wettkampftag=self.wtag).count()
        self.assertEqual(total_matches, 24)  # 6 Runden × 2 Begegnungen × 2 Match-Objekte


class SpielplanTemplateAPITests(BaseAPITestCase):
    """Tests für die Spielplan-Template API."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff, groesse=4)

    def test_get_default_template(self):
        r = self.get(f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIn('rows', data)
        self.assertFalse(data['is_custom'])

    def test_set_custom_template(self):
        from wettkampf.api import _SPIELPLAENE
        rows = [{'number': r[0], 'pair': r[1], 'home': r[2], 'away': r[3]} for r in _SPIELPLAENE[4]]
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template',
            {'rows': rows},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['is_custom'])

    def test_reset_custom_template(self):
        from wettkampf.api import _SPIELPLAENE
        rows = [{'number': r[0], 'pair': r[1], 'home': r[2], 'away': r[3]} for r in _SPIELPLAENE[4]]
        self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template',
            {'rows': rows},
            user=self.staff,
        )
        r = self.delete(f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.veranstaltung.refresh_from_db()
        self.assertIsNone(self.veranstaltung.custom_spielplan)


class TabelleAPITests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff, groesse=4)

    def test_get_tabelle_empty(self):
        r = self.get(f'/api/veranstaltungen/{self.veranstaltung.id}/tabelle', user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])

    def test_startaufstellung_set(self):
        region = self.make_region('R2')
        mannschaften = []
        for i in range(4):
            v = self.make_verein(region=region, name=f'SA{i}', identifier=f'sa{i}')
            m = self.make_mannschaft(verein=v, sportjahr=2025, veranstaltung=self.veranstaltung, nummer=i + 1)
            mannschaften.append(m)
        ids = [m.id for m in mannschaften]
        r = self.post_json(
            f'/api/veranstaltungen/{self.veranstaltung.id}/tabelle/startaufstellung',
            {'team_ids': ids},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        for i, m in enumerate(mannschaften, 1):
            m.refresh_from_db()
            self.assertEqual(m.startposition, i)

    def test_startaufstellung_wrong_ids(self):
        r = self.post_json(
            f'/api/veranstaltungen/{self.veranstaltung.id}/tabelle/startaufstellung',
            {'team_ids': [999999]},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 400)


class WettkampftagTokenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff)
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)

    def test_generate_token(self):
        r = self.post_json(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}/token', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIn('code', data)
        self.assertEqual(len(data['code']), 6)

    def test_get_token(self):
        self.post_json(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}/token', {}, user=self.staff)
        r = self.get(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}/token', user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_get_token_not_found(self):
        r = self.get(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}/token', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_delete_token(self):
        # Issue #200: widerruft nur den offenen PIN, Verbindungen bleiben bestehen.
        from wettkampf.models import WettkampftagPin, WettkampftagToken
        conn = WettkampftagToken.create_for(self.wtag, None)
        conn.save()
        self.post_json(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}/token', {}, user=self.staff)
        r = self.delete(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}/token', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(WettkampftagPin.objects.filter(wettkampftag=self.wtag).exists())
        self.assertTrue(WettkampftagToken.objects.filter(pk=conn.pk).exists())

    def test_delete_token_not_found(self):
        # Issue #200: 404, wenn kein offener PIN existiert (auch wenn Verbindungen vorhanden sind).
        from wettkampf.models import WettkampftagToken
        WettkampftagToken.create_for(self.wtag, None).save()
        r = self.delete(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}/token', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_generate_token_replaces_existing(self):
        r1 = self.post_json(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}/token', {}, user=self.staff)
        code1 = r1.json()['code']
        # Issue #200: ersetzt nur den offenen PIN, bestehende Verbindungen bleiben.
        from wettkampf.models import WettkampftagPin, WettkampftagToken
        conn = WettkampftagToken.create_for(self.wtag, None)
        conn.save()
        self.post_json(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}/token', {}, user=self.staff)
        self.assertEqual(WettkampftagPin.objects.filter(wettkampftag=self.wtag).count(), 1)
        self.assertTrue(WettkampftagToken.objects.filter(pk=conn.pk).exists())
