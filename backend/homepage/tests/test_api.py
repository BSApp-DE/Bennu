"""Tests für die Homepage-API (HomepageController)."""
import datetime

from homepage.models import HomepageConfig
from tests_base import BaseAPITestCase
from wettkampf.models import Veranstaltung, Wettkampftag

CONFIG_URL = '/api/homepage/config'
NAECHSTE_URL = '/api/homepage/naechste-wettkampftage'


class HomepageConfigReadTests(BaseAPITestCase):
    def test_get_config_oeffentlich_ohne_login(self):
        r = self.client.get(CONFIG_URL)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {'widgets': []})

    def test_get_config_liefert_gespeicherte_widgets(self):
        config = HomepageConfig.get_singleton()
        config.widgets = [{'type': 'text_block', 'content': '<p>Hallo</p>'}]
        config.save()
        r = self.client.get(CONFIG_URL)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['widgets'], [{'type': 'text_block', 'content': '<p>Hallo</p>'}])


class HomepageConfigUpdateTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.user = self.make_user('normaluser')
        self.staff = self.make_staff()

    def test_update_als_normaler_user_403(self):
        r = self.patch_json(CONFIG_URL, {'widgets': []}, user=self.user)
        self.assertEqual(r.status_code, 403)

    def test_update_unauthenticated_401(self):
        r = self.client.patch(
            CONFIG_URL, data='{"widgets": []}', content_type='application/json',
        )
        self.assertEqual(r.status_code, 401)

    def test_update_als_staff_speichert_widgets(self):
        widgets = [{'type': 'naechste_wettkampftage', 'count': 3}]
        r = self.patch_json(CONFIG_URL, {'widgets': widgets}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['widgets'], widgets)
        self.assertEqual(HomepageConfig.get_singleton().widgets, widgets)

    def test_update_saniert_html_in_text_block(self):
        widgets = [{'type': 'text_block', 'content': '<p>Hallo</p><script>alert(1)</script>'}]
        r = self.patch_json(CONFIG_URL, {'widgets': widgets}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        content = r.json()['widgets'][0]['content']
        self.assertIn('<p>Hallo</p>', content)
        self.assertNotIn('<script>', content)

    def test_update_laesst_andere_widget_typen_unveraendert(self):
        widgets = [{'type': 'naechste_wettkampftage', 'count': 5, 'title': 'Termine'}]
        r = self.patch_json(CONFIG_URL, {'widgets': widgets}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['widgets'], widgets)


class NaechsteWettkampftageTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()

    def _make_tag(self, datum, phase=Veranstaltung.Phase.LAUFEND, tag=1, sportjahr=2025):
        liga = self.make_liga(name=f'Liga-{datum}-{tag}')
        veranstaltung = Veranstaltung.objects.create(
            name='Testveranstaltung',
            sportjahr=sportjahr,
            liga=liga,
            ligaleiter=self.staff,
            meldedeadline=datetime.date(2025, 6, 1),
            groesse=4,
            phase=phase,
        )
        return Wettkampftag.objects.create(veranstaltung=veranstaltung, tag=tag, datum=datum)

    def test_oeffentlich_ohne_login(self):
        r = self.client.get(NAECHSTE_URL)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])

    def test_liefert_kuenftige_veranstaltungen_aller_phasen(self):
        today = datetime.date.today()
        morgen = today + datetime.timedelta(days=1)
        gestern = today - datetime.timedelta(days=1)

        # Künftig + LAUFEND → erscheint
        self._make_tag(morgen, phase=Veranstaltung.Phase.LAUFEND, tag=1)
        # Vergangenheit → erscheint nicht
        self._make_tag(gestern, phase=Veranstaltung.Phase.LAUFEND, tag=2)
        # Künftig + GEPLANT → erscheint (Issue #38: keine Phasen-Einschränkung)
        self._make_tag(morgen, phase=Veranstaltung.Phase.GEPLANT, tag=3)

        r = self.client.get(NAECHSTE_URL)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 2)
        self.assertTrue(all(d['datum'] == morgen.isoformat() for d in data))

    def test_count_parameter_begrenzt_ergebnisse(self):
        morgen = datetime.date.today() + datetime.timedelta(days=1)
        for i in range(3):
            self._make_tag(morgen, phase=Veranstaltung.Phase.LAUFEND, tag=i + 1)

        r = self.client.get(NAECHSTE_URL, {'count': 2})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 2)
