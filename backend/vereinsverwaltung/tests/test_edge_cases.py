"""Edge-Case-Tests für vereinsverwaltung: fehlende Pfade abdecken."""
import datetime

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT, encode_multipart, BOUNDARY

from tests_base import BaseAPITestCase

REGIONEN_URL = '/api/regionen'
VEREINE_URL = '/api/vereine'
MITGLIEDER_URL = '/api/mitglieder'


class VereinUpdateEdgeCaseTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='TV Update', identifier='tvupdate')

    def test_update_verein_region(self):
        new_region = self.make_region('Neue Region')
        r = self.patch_json(f'{VEREINE_URL}/{self.verein.id}', {'region_id': new_region.id}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.verein.refresh_from_db()
        self.assertEqual(self.verein.region_id, new_region.id)

    def test_update_verein_invalid_region(self):
        r = self.patch_json(f'{VEREINE_URL}/{self.verein.id}', {'region_id': 999999}, user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_update_verein_website(self):
        r = self.patch_json(f'{VEREINE_URL}/{self.verein.id}', {'website': 'https://example.de'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.verein.refresh_from_db()
        self.assertEqual(self.verein.website, 'https://example.de')

    def test_update_verein_description(self):
        r = self.patch_json(f'{VEREINE_URL}/{self.verein.id}', {'description': 'Ein Verein'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.verein.refresh_from_db()
        self.assertEqual(self.verein.description, 'Ein Verein')

    def test_update_verein_forbidden(self):
        user = self.make_user('noright')
        r = self.patch_json(f'{VEREINE_URL}/{self.verein.id}', {'name': 'X'}, user=user)
        self.assertEqual(r.status_code, 403)

    def test_delete_verein_forbidden(self):
        user = self.make_user('noright')
        r = self.delete(f'{VEREINE_URL}/{self.verein.id}', user=user)
        self.assertEqual(r.status_code, 403)


class MitgliedUpdateEdgeCaseTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region)
        self.mitglied = self.make_mitglied(verein=self.verein, vorname='Karl', nachname='Test', nr='EDGE001')

    def test_update_mitglied_nationalitaet(self):
        r = self.patch_json(f'{MITGLIEDER_URL}/{self.mitglied.id}', {'nationalitaet': 'AT'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.mitglied.refresh_from_db()
        self.assertEqual(self.mitglied.nationalitaet, 'AT')

    def test_update_mitglied_beitrittsdatum(self):
        r = self.patch_json(f'{MITGLIEDER_URL}/{self.mitglied.id}', {'beitrittsdatum': '2022-03-01'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.mitglied.refresh_from_db()
        self.assertEqual(self.mitglied.beitrittsdatum, datetime.date(2022, 3, 1))

    def test_update_mitglied_verein_transfer(self):
        new_verein = self.make_verein(region=self.region, name='TV Neu', identifier='tvneu')
        r = self.patch_json(f'{MITGLIEDER_URL}/{self.mitglied.id}', {'verein_id': new_verein.id}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.mitglied.refresh_from_db()
        self.assertEqual(self.mitglied.verein_id, new_verein.id)

    def test_update_mitglied_invalid_verein(self):
        r = self.patch_json(f'{MITGLIEDER_URL}/{self.mitglied.id}', {'verein_id': 999999}, user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_update_mitglied_duplicate_mitgliedsnummer(self):
        self.make_mitglied(verein=self.verein, nr='DUPNR999')
        r = self.patch_json(f'{MITGLIEDER_URL}/{self.mitglied.id}', {'mitgliedsnummer': 'DUPNR999'}, user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_update_mitglied_same_mitgliedsnummer_ok(self):
        r = self.patch_json(f'{MITGLIEDER_URL}/{self.mitglied.id}', {'mitgliedsnummer': 'EDGE001'}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_update_mitglied_not_found(self):
        r = self.patch_json(f'{MITGLIEDER_URL}/999999', {'vorname': 'X'}, user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_update_mitglied_strip_spaces_from_number(self):
        r = self.patch_json(f'{MITGLIEDER_URL}/{self.mitglied.id}', {'mitgliedsnummer': 'NEW 002'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.mitglied.refresh_from_db()
        self.assertEqual(self.mitglied.mitgliedsnummer, 'NEW002')

    def test_update_mitglied_forbidden(self):
        user = self.make_user('noright')
        r = self.patch_json(f'{MITGLIEDER_URL}/{self.mitglied.id}', {'vorname': 'X'}, user=user)
        self.assertEqual(r.status_code, 403)

    def test_delete_mitglied_not_found(self):
        r = self.delete(f'{MITGLIEDER_URL}/999999', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_delete_mitglied_forbidden(self):
        user = self.make_user('noright')
        r = self.delete(f'{MITGLIEDER_URL}/{self.mitglied.id}', user=user)
        self.assertEqual(r.status_code, 403)


class MitgliedGetEdgeCaseTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region)

    def test_get_mitglied_forbidden_for_regular_user(self):
        user = self.make_user('noright')
        m = self.make_mitglied(verein=self.verein, nr='GETEDGE01')
        r = self.get(f'{MITGLIEDER_URL}/{m.id}', user=user)
        self.assertEqual(r.status_code, 403)


class MitgliedLigaleiterRegionScopingTests(BaseAPITestCase):
    """Issue #26 — Ligaleiter darf update/delete/foto nur bei Mitgliedern der eigenen
    (BFS-)Region(en) ausführen, analog zum bereits korrekt gescopten `get_mitglied`."""

    def setUp(self):
        super().setUp()
        self.region_eigen = self.make_region('Eigene Region')
        self.region_fremd = self.make_region('Fremde Region')
        self.verein_eigen = self.make_verein(region=self.region_eigen, name='TV Eigen', identifier='tveigen')
        self.verein_fremd = self.make_verein(region=self.region_fremd, name='TV Fremd', identifier='tvfremd')
        self.mitglied_eigen = self.make_mitglied(verein=self.verein_eigen, nr='LL-EIGEN')
        self.mitglied_fremd = self.make_mitglied(verein=self.verein_fremd, nr='LL-FREMD')

        self.ligaleiter = self.make_user('ligaleiter_scope')
        self.ligaleiter = self.grant(
            self.ligaleiter, 'change_liga', 'change_vereinsmitglied', 'delete_vereinsmitglied',
        )
        liga = self.make_liga(region=self.region_eigen)
        liga.verantwortlicher = self.ligaleiter
        liga.save()

    def test_update_mitglied_fremder_region_forbidden(self):
        r = self.patch_json(
            f'{MITGLIEDER_URL}/{self.mitglied_fremd.id}', {'vorname': 'X'}, user=self.ligaleiter,
        )
        self.assertEqual(r.status_code, 403)

    def test_update_mitglied_eigener_region_ok(self):
        r = self.patch_json(
            f'{MITGLIEDER_URL}/{self.mitglied_eigen.id}', {'vorname': 'X'}, user=self.ligaleiter,
        )
        self.assertEqual(r.status_code, 200)

    def test_delete_mitglied_fremder_region_forbidden(self):
        r = self.delete(f'{MITGLIEDER_URL}/{self.mitglied_fremd.id}', user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)
        self.assertTrue(type(self.mitglied_fremd).objects.filter(pk=self.mitglied_fremd.pk).exists())

    def test_upload_foto_fremder_region_forbidden(self):
        upload = SimpleUploadedFile('foto.png', b'not-a-real-image', content_type='image/png')
        data = encode_multipart(BOUNDARY, {'foto': upload})
        r = self.client.patch(
            f'{MITGLIEDER_URL}/{self.mitglied_fremd.id}/foto', data=data,
            content_type=MULTIPART_CONTENT, **self.auth(self.ligaleiter),
        )
        self.assertEqual(r.status_code, 403)

    def test_delete_foto_fremder_region_forbidden(self):
        r = self.delete(f'{MITGLIEDER_URL}/{self.mitglied_fremd.id}/foto', user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)


class RegionLogoPermissionTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()

    def test_delete_region_logo_not_staff_no_permission(self):
        user = self.make_user('noright')
        r = self.delete(f'{REGIONEN_URL}/{self.region.id}/logo', user=user)
        self.assertEqual(r.status_code, 403)

    def test_delete_region_logo_staff_no_logo(self):
        """Löschen ohne Logo läuft trotzdem durch (idempotent)."""
        r = self.delete(f'{REGIONEN_URL}/{self.region.id}/logo', user=self.staff)
        self.assertEqual(r.status_code, 204)
