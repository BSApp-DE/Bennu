"""Tests für die App-Einstellungen-API (EinstellungenController)."""
import datetime

from einstellungen.models import AppSetting
from tests_base import BaseAPITestCase

EINSTELLUNGEN_URL = '/api/einstellungen'
ALLE_URL = '/api/einstellungen/alle'


class EinstellungenReadTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.user = self.make_user('normaluser')
        self.staff = self.make_staff()

    def test_get_default_sportjahr_ist_aktuelles_jahr(self):
        r = self.get(EINSTELLUNGEN_URL, user=self.user)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['aktuelles_sportjahr'], datetime.date.today().year)

    def test_get_liest_gesetzten_wert(self):
        AppSetting.objects.create(key='aktuelles_sportjahr', value='2030')
        r = self.get(EINSTELLUNGEN_URL, user=self.user)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['aktuelles_sportjahr'], 2030)

    def test_get_unauthenticated_401(self):
        r = self.client.get(EINSTELLUNGEN_URL)
        self.assertEqual(r.status_code, 401)


class EinstellungenUpdateTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.user = self.make_user('normaluser')
        self.staff = self.make_staff()

    def test_update_als_normaler_user_403(self):
        r = self.patch_json(EINSTELLUNGEN_URL, {'aktuelles_sportjahr': 2030}, user=self.user)
        self.assertEqual(r.status_code, 403)

    def test_update_als_staff_setzt_wert(self):
        r = self.patch_json(EINSTELLUNGEN_URL, {'aktuelles_sportjahr': 2030}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['aktuelles_sportjahr'], 2030)
        self.assertEqual(AppSetting.get('aktuelles_sportjahr'), '2030')

    def test_update_ohne_wert_aendert_nichts(self):
        AppSetting.objects.create(key='aktuelles_sportjahr', value='2030')
        r = self.patch_json(EINSTELLUNGEN_URL, {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['aktuelles_sportjahr'], 2030)


class EinstellungenAlleTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.user = self.make_user('normaluser')
        self.staff = self.make_staff()

    def test_list_alle_als_normaler_user_403(self):
        r = self.get(ALLE_URL, user=self.user)
        self.assertEqual(r.status_code, 403)

    def test_list_alle_als_staff(self):
        AppSetting.objects.create(key='smtp_host', value='mail.example.com')
        AppSetting.objects.create(key='smtp_password', value='geheim', is_secret=True)
        r = self.get(ALLE_URL, user=self.staff)
        self.assertEqual(r.status_code, 200)
        items = {i['key']: i for i in r.json()}
        self.assertEqual(items['smtp_host']['value'], 'mail.example.com')
        self.assertTrue(items['smtp_host']['is_set'])
        # Secret-Werte werden nie zurückgegeben
        self.assertIsNone(items['smtp_password']['value'])
        self.assertTrue(items['smtp_password']['is_secret'])
        self.assertTrue(items['smtp_password']['is_set'])

    def test_update_alle_als_normaler_user_403(self):
        r = self.patch_json(ALLE_URL, {'settings': [{'key': 'smtp_host', 'value': 'x'}]}, user=self.user)
        self.assertEqual(r.status_code, 403)

    def test_update_alle_setzt_normale_werte(self):
        r = self.patch_json(
            ALLE_URL,
            {'settings': [{'key': 'smtp_host', 'value': 'mail.example.com', 'is_secret': False}]},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(AppSetting.get('smtp_host'), 'mail.example.com')

    def test_update_alle_ueberschreibt_secret_nicht_bei_leerem_wert(self):
        AppSetting.objects.create(key='smtp_password', value='altes-passwort', is_secret=True)
        r = self.patch_json(
            ALLE_URL,
            {'settings': [{'key': 'smtp_password', 'value': '', 'is_secret': True}]},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        # Leeres Passwort-Feld behält den bestehenden Wert
        self.assertEqual(AppSetting.get('smtp_password'), 'altes-passwort')

    def test_update_alle_setzt_secret_bei_neuem_wert(self):
        r = self.patch_json(
            ALLE_URL,
            {'settings': [{'key': 'smtp_password', 'value': 'neues-passwort', 'is_secret': True}]},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(AppSetting.get('smtp_password'), 'neues-passwort')
