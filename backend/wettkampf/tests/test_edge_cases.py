"""Edge-Cases für wettkampf: fehlende Pfade abdecken."""
import datetime

from tests_base import BaseAPITestCase
from wettkampf.models import (
    Liga, Veranstaltung, Mannschaft, )

LIGEN_URL = '/api/ligen'
VERANSTALTUNGEN_URL = '/api/veranstaltungen'
WETTKAMPFTAGE_URL = '/api/wettkampftage'
MANNSCHAFTEN_URL = '/api/mannschaften'


class LigaUpdateEdgeCaseTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.disziplin = self.make_disziplin()
        self.liga = self.make_liga(region=self.region, disziplin=self.disziplin)

    def test_update_liga_region(self):
        new_region = self.make_region('AndereRegion')
        r = self.patch_json(f'{LIGEN_URL}/{self.liga.id}', {'region_id': new_region.id}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.liga.refresh_from_db()
        self.assertEqual(self.liga.region_id, new_region.id)

    def test_update_liga_disziplin(self):
        new_d = self.make_disziplin('Compound')
        r = self.patch_json(f'{LIGEN_URL}/{self.liga.id}', {'disziplin_id': new_d.id}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_update_liga_uebergeordnete(self):
        parent = self.make_liga(region=self.region, disziplin=self.disziplin, name='Bundesliga')
        r = self.patch_json(f'{LIGEN_URL}/{self.liga.id}', {'uebergeordnete_liga_id': parent.id}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.liga.refresh_from_db()
        self.assertEqual(self.liga.uebergeordnete_liga_id, parent.id)

    def test_update_liga_clear_uebergeordnete(self):
        parent = self.make_liga(region=self.region, disziplin=self.disziplin, name='BL2')
        self.liga.uebergeordnete_liga = parent
        self.liga.save()
        r = self.patch_json(f'{LIGEN_URL}/{self.liga.id}', {'uebergeordnete_liga_id': None}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.liga.refresh_from_db()
        self.assertIsNone(self.liga.uebergeordnete_liga_id)

    def test_update_liga_verantwortlicher(self):
        user = self.make_user('veranto')
        r = self.patch_json(f'{LIGEN_URL}/{self.liga.id}', {'verantwortlicher_id': user.id}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_update_liga_not_found(self):
        r = self.patch_json(f'{LIGEN_URL}/999999', {'name': 'X'}, user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_delete_liga_not_found(self):
        r = self.delete(f'{LIGEN_URL}/999999', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_create_liga_with_parent(self):
        parent = self.make_liga(region=self.region, disziplin=self.disziplin, name='Oberliga')
        r = self.post_json(LIGEN_URL, {
            'name': 'Unterliga',
            'region_id': self.region.id,
            'disziplin_id': self.disziplin.id,
            'uebergeordnete_liga_id': parent.id,
            'beschreibung': '',
        }, user=self.staff)
        self.assertEqual(r.status_code, 200)
        liga = Liga.objects.get(name='Unterliga')
        self.assertEqual(liga.uebergeordnete_liga_id, parent.id)


class VeranstaltungEdgeCaseTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga()
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff, sportjahr=2025)

    def test_update_veranstaltung_phase(self):
        r = self.patch_json(f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
                            {'phase': Veranstaltung.Phase.LAUFEND}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.veranstaltung.refresh_from_db()
        self.assertEqual(self.veranstaltung.phase, Veranstaltung.Phase.LAUFEND)

    def test_update_veranstaltung_meldedeadline(self):
        r = self.patch_json(f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
                            {'meldedeadline': '2025-12-01'}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_update_veranstaltung_groesse(self):
        r = self.patch_json(f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
                            {'groesse': 6}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_update_veranstaltung_liga(self):
        new_liga = self.make_liga(name='Neue Liga')
        r = self.patch_json(f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
                            {'liga_id': new_liga.id}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_update_veranstaltung_ligaleiter(self):
        new_ll = self.make_user('newll')
        r = self.patch_json(f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
                            {'ligaleiter_id': new_ll.id}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_update_veranstaltung_sportjahr(self):
        r = self.patch_json(f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}',
                            {'sportjahr': 2026}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_list_veranstaltungen_by_sportjahr(self):
        self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff, sportjahr=2030)
        r = self.get(VERANSTALTUNGEN_URL, user=self.staff, sportjahr=2025)
        self.assertEqual(r.status_code, 200)
        for v in r.json():
            self.assertEqual(v['sportjahr'], 2025)

    def test_create_veranstaltung_invalid_liga(self):
        r = self.post_json(VERANSTALTUNGEN_URL, {
            'name': 'Test',
            'sportjahr': 2027,
            'liga_id': 999999,
            'ligaleiter_id': self.staff.id,
            'meldedeadline': '2027-01-01',
            'groesse': 4,
        }, user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_veranstaltung_forbidden(self):
        user = self.make_user('noright')
        r = self.get(VERANSTALTUNGEN_URL, user=user)
        self.assertEqual(r.status_code, 403)


class WettkampftagEdgeCaseTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff)
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)

    def test_update_datum(self):
        r = self.patch_json(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}', {'datum': '2025-11-01'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.wtag.refresh_from_db()
        self.assertEqual(self.wtag.datum, datetime.date(2025, 11, 1))

    def test_update_ausrichter(self):
        verein = self.make_verein()
        r = self.patch_json(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}', {'ausrichter_id': verein.id}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_update_clear_ausrichter(self):
        verein = self.make_verein()
        self.wtag.ausrichter = verein
        self.wtag.save()
        r = self.patch_json(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}', {'ausrichter_id': None}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_update_wettkampftag_in_abgeschlossen_rejected(self):
        self.veranstaltung.phase = Veranstaltung.Phase.ABGESCHLOSSEN
        self.veranstaltung.save()
        r = self.patch_json(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}', {'ortsname': 'X'}, user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_delete_wettkampftag_in_abgeschlossen_rejected(self):
        self.veranstaltung.phase = Veranstaltung.Phase.ABGESCHLOSSEN
        self.veranstaltung.save()
        r = self.delete(f'{WETTKAMPFTAGE_URL}/{self.wtag.id}', user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_wettkampftag_not_found(self):
        r = self.get(f'{WETTKAMPFTAGE_URL}/999999', user=self.staff)
        self.assertEqual(r.status_code, 404)


class MannschaftRenumberTests(BaseAPITestCase):
    """Testet die Renummerierungs-Logik bei Mannschaftsverwaltung."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='RenumTV', identifier='renum')
        # 2 Ligen mit unterschiedlicher Tiefe
        self.liga1 = self.make_liga(region=self.region, name='Bundesliga')
        self.liga2 = self.make_liga(region=self.region, name='Landesliga')
        self.liga2.uebergeordnete_liga = self.liga1
        self.liga2.save()

    def test_renumber_after_delete(self):
        v1 = self.make_veranstaltung(liga=self.liga1, ligaleiter=self.staff, sportjahr=2025)
        v2 = self.make_veranstaltung(liga=self.liga2, ligaleiter=self.staff, sportjahr=2025)
        m1 = Mannschaft.objects.create(verein=self.verein, sportjahr=2025, nummer=1, veranstaltung=v1)
        m2 = Mannschaft.objects.create(verein=self.verein, sportjahr=2025, nummer=2, veranstaltung=v2)
        # m1 löschen
        v1.phase = Veranstaltung.Phase.GEPLANT
        v1.save()
        self.delete(f'{MANNSCHAFTEN_URL}/{m1.id}', user=self.staff)
        m2.refresh_from_db()
        self.assertEqual(m2.nummer, 1)

    def test_create_mannschaft_numbers_correctly(self):
        disziplin_id = self.make_disziplin().id
        # Erste Mannschaft
        r1 = self.post_json(
            MANNSCHAFTEN_URL,
            {'verein_id': self.verein.id, 'sportjahr': 2025, 'disziplin_id': disziplin_id},
            user=self.staff,
        )
        self.assertEqual(r1.status_code, 200)
        # Zweite Mannschaft
        r2 = self.post_json(
            MANNSCHAFTEN_URL,
            {'verein_id': self.verein.id, 'sportjahr': 2025, 'disziplin_id': disziplin_id},
            user=self.staff,
        )
        self.assertEqual(r2.status_code, 200)
        mannschaften = list(Mannschaft.objects.filter(verein=self.verein, sportjahr=2025).order_by('nummer'))
        self.assertEqual(mannschaften[0].nummer, 1)
        self.assertEqual(mannschaften[1].nummer, 2)


class SpielplanEdgeCaseTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff, groesse=4)
        self.veranstaltung.phase = Veranstaltung.Phase.LAUFEND
        self.veranstaltung.save()
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)

    def test_spielplan_wrong_team_count(self):
        # Nur 2 Mannschaften, aber groesse=4
        for i in range(2):
            v = self.make_verein(region=self.region, name=f'W{i}', identifier=f'w{i}')
            self.make_mannschaft(verein=v, sportjahr=2025, veranstaltung=self.veranstaltung, nummer=i + 1)
        r = self.post_json(f'/api/wettkampftage/{self.wtag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_get_spielplan_empty(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/spielplan', user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])

    def test_spielplan_forbidden(self):
        user = self.make_user('noright')
        r = self.post_json(f'/api/wettkampftage/{self.wtag.id}/spielplan', {}, user=user)
        self.assertEqual(r.status_code, 403)
