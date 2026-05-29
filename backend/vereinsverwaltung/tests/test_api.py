"""Tests für RegionController, VereinController, VereinsmigliedController."""
import datetime

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Region, Verein, Vereinsmitglied

REGIONEN_URL = '/api/regionen'
VEREINE_URL = '/api/vereine'
MITGLIEDER_URL = '/api/mitglieder'


class RegionTests(BaseAPITestCase):

    def test_list_regionen_staff(self):
        staff = self.make_staff()
        self.make_region('Bayern')
        r = self.get(REGIONEN_URL, user=staff)
        self.assertEqual(r.status_code, 200)
        names = [x['region_name'] for x in r.json()]
        self.assertIn('Bayern', names)

    def test_list_regionen_regular_user(self):
        user = self.make_user('reguser')
        self.make_region()
        r = self.get(REGIONEN_URL, user=user)
        self.assertEqual(r.status_code, 200)

    def test_list_regionen_unauthenticated(self):
        r = self.get(REGIONEN_URL)
        self.assertEqual(r.status_code, 401)


class VereinListTests(BaseAPITestCase):

    def test_list_vereine_staff(self):
        staff = self.make_staff()
        self.make_verein(name='TV Alpha')
        r = self.get(VEREINE_URL, user=staff)
        self.assertEqual(r.status_code, 200)
        names = [v['name'] for v in r.json()]
        self.assertIn('TV Alpha', names)

    def test_list_vereine_forbidden(self):
        user = self.make_user('noright')
        r = self.get(VEREINE_URL, user=user)
        self.assertEqual(r.status_code, 403)

    def test_list_vereine_with_permission(self):
        user = self.make_user('viewer')
        user = self.grant(user, 'view_verein')
        r = self.get(VEREINE_URL, user=user)
        self.assertEqual(r.status_code, 200)


class VereinCRUDTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()

    def test_create_verein(self):
        r = self.post_json(VEREINE_URL, {
            'name': 'SV Neu',
            'identifier': 'svneu',
            'region_id': self.region.id,
            'website': '',
            'description': '',
        }, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Verein.objects.filter(identifier='svneu').exists())

    def test_create_verein_duplicate_identifier(self):
        self.make_verein(region=self.region, identifier='dupid')
        r = self.post_json(VEREINE_URL, {
            'name': 'SV Dup',
            'identifier': 'dupid',
            'region_id': self.region.id,
            'website': '',
            'description': '',
        }, user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_create_verein_invalid_region(self):
        r = self.post_json(VEREINE_URL, {
            'name': 'SV Bad',
            'identifier': 'svbad',
            'region_id': 999999,
            'website': '',
            'description': '',
        }, user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_get_verein(self):
        verein = self.make_verein(region=self.region, name='TV Get')
        r = self.get(f'{VEREINE_URL}/{verein.id}', user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['name'], 'TV Get')

    def test_get_verein_not_found(self):
        r = self.get(f'{VEREINE_URL}/999999', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_update_verein(self):
        verein = self.make_verein(region=self.region, name='OldName')
        r = self.patch_json(f'{VEREINE_URL}/{verein.id}', {'name': 'NewName'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        verein.refresh_from_db()
        self.assertEqual(verein.name, 'NewName')

    def test_update_verein_duplicate_identifier(self):
        v1 = self.make_verein(region=self.region, name='V1', identifier='ident1')
        v2 = self.make_verein(region=self.region, name='V2', identifier='ident2')
        r = self.patch_json(f'{VEREINE_URL}/{v2.id}', {'identifier': 'ident1'}, user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_delete_verein(self):
        verein = self.make_verein(region=self.region, name='ToDelete')
        r = self.delete(f'{VEREINE_URL}/{verein.id}', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(Verein.objects.filter(name='ToDelete').exists())

    def test_delete_verein_not_found(self):
        r = self.delete(f'{VEREINE_URL}/999999', user=self.staff)
        self.assertEqual(r.status_code, 404)


class VereinsmigliedTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.verein = self.make_verein()

    def _mitglied_data(self, nr='MN9999'):
        return {
            'vorname': 'Anna',
            'nachname': 'Muster',
            'geburtsdatum': '1995-05-15',
            'nationalitaet': 'DE',
            'mitgliedsnummer': nr,
            'verein_id': self.verein.id,
            'beitrittsdatum': '2020-01-01',
            'kampfrichter': False,
        }

    def test_list_mitglieder(self):
        self.make_mitglied(verein=self.verein)
        r = self.get(MITGLIEDER_URL, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertGreater(len(r.json()), 0)

    def test_list_mitglieder_filter_by_verein(self):
        v2 = self.make_verein(name='TV Other', identifier='tvother')
        self.make_mitglied(verein=self.verein, vorname='Heim', nr='MN1001')
        self.make_mitglied(verein=v2, vorname='Gast', nr='MN1002')
        r = self.get(MITGLIEDER_URL, user=self.staff, verein_id=self.verein.id)
        self.assertEqual(r.status_code, 200)
        names = [m['vorname'] for m in r.json()]
        self.assertIn('Heim', names)
        self.assertNotIn('Gast', names)

    def test_create_mitglied(self):
        r = self.post_json(MITGLIEDER_URL, self._mitglied_data(), user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Vereinsmitglied.objects.filter(mitgliedsnummer='MN9999').exists())

    def test_create_mitglied_strips_spaces_from_number(self):
        data = self._mitglied_data(nr='MN 1234')
        r = self.post_json(MITGLIEDER_URL, data, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Vereinsmitglied.objects.filter(mitgliedsnummer='MN1234').exists())

    def test_create_mitglied_duplicate_number(self):
        self.make_mitglied(verein=self.verein, nr='DUPNR01')
        r = self.post_json(MITGLIEDER_URL, self._mitglied_data(nr='DUPNR01'), user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_get_mitglied(self):
        m = self.make_mitglied(verein=self.verein, vorname='Hanna', nr='GETME01')
        r = self.get(f'{MITGLIEDER_URL}/{m.id}', user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['vorname'], 'Hanna')

    def test_get_mitglied_not_found(self):
        r = self.get(f'{MITGLIEDER_URL}/999999', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_update_mitglied_name(self):
        m = self.make_mitglied(verein=self.verein, nachname='Alt', nr='UPDME01')
        r = self.patch_json(f'{MITGLIEDER_URL}/{m.id}', {'nachname': 'Neu'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        m.refresh_from_db()
        self.assertEqual(m.nachname, 'Neu')

    def test_update_mitglied_kampfrichter_without_user(self):
        m = self.make_mitglied(verein=self.verein, nr='KR001')
        r = self.patch_json(f'{MITGLIEDER_URL}/{m.id}', {'kampfrichter': True}, user=self.staff)
        self.assertEqual(r.status_code, 400)

    def test_delete_mitglied(self):
        m = self.make_mitglied(verein=self.verein, nr='DELME01')
        r = self.delete(f'{MITGLIEDER_URL}/{m.id}', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(Vereinsmitglied.objects.filter(pk=m.pk).exists())

    def test_mitglieder_forbidden(self):
        user = self.make_user('noright')
        r = self.get(MITGLIEDER_URL, user=user)
        self.assertEqual(r.status_code, 403)
