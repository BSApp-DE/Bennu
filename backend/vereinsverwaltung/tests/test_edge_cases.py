"""Edge-Case-Tests für vereinsverwaltung: fehlende Pfade abdecken."""
import datetime
import io

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Region, Verein, Vereinsmitglied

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

    def test_kampfrichter_with_linked_user(self):
        """Kampfrichter-Flag kann nur gesetzt werden wenn User verknüpft ist."""
        from django.contrib.auth import get_user_model
        User = get_user_model()
        user = User.objects.create_user(username='kr_user', password='Testpass123!')
        self.mitglied.user = user
        self.mitglied.save()
        r = self.patch_json(f'{MITGLIEDER_URL}/{self.mitglied.id}', {'kampfrichter': True}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.mitglied.refresh_from_db()
        self.assertTrue(self.mitglied.kampfrichter)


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
