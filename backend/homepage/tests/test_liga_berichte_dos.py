"""Security-Review M1 (Issue #158): Stored-DoS über die öffentlichen Liga-Berichte-Endpoints."""
import importlib
import time
from unittest import mock

from django.apps import apps
from django.core.cache import cache, caches
from django.test import override_settings

from homepage.models import LigaBericht
from homepage.schemas import TEXT_MAX
from homepage.tests.test_liga_berichte import BASE, LigaBerichtBase

LANG = '<p>' + 'Wort ' * 100 + '</p>'


class TextLimitTests(LigaBerichtBase):

    def test_text_an_der_grenze_wird_akzeptiert_darueber_422(self):
        passend = '<p>' + 'x' * (TEXT_MAX - 7) + '</p>'
        self.assertEqual(len(passend), TEXT_MAX)
        self.assertEqual(self.post_json(BASE, self.body(text=passend, author='A'), self.admin).status_code, 201)
        zu_lang = '<p>' + 'x' * TEXT_MAX + '</p>'
        r = self.post_json(BASE, self.body(text=zu_lang, author='A'), self.admin)
        self.assertEqual(r.status_code, 422)
        self.assertEqual(LigaBericht.objects.count(), 1)

    def test_patch_mit_zu_langem_text_422_und_text_unveraendert(self):
        b = self.make(text='<p>kurz</p>')
        zu_lang = '<p>' + 'x' * TEXT_MAX + '</p>'
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'text': zu_lang}, self.admin).status_code, 422)
        b.refresh_from_db()
        self.assertEqual(b.text, '<p>kurz</p>')

    def test_verschachtelte_listen_bleiben_schnell(self):
        # Verschachtelung überlebt die Allowlist; Text im Limit darf nie lange blockieren
        text = '<ul>' + '<li>' * 5000 + 'x' + '</li>' * 5000 + '</ul>'
        self.assertLess(len(text), TEXT_MAX)
        start = time.monotonic()
        r = self.post_json(BASE, self.body(text=text, author='A'), self.admin)
        self.assertEqual(r.status_code, 201, r.content)
        b_id = r.json()['id']
        start_lesen = time.monotonic()
        for url in (BASE, f'{BASE}/alle', f'{BASE}/{b_id}'):
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertLess(time.monotonic() - start_lesen, 2.0)
        self.assertLess(start_lesen - start, 10.0)


class GespeicherterAuszugTests(LigaBerichtBase):

    def test_auszug_wird_beim_anlegen_berechnet_und_gespeichert(self):
        r = self.post_json(BASE, self.body(text=LANG, author='A'), self.leiter_a)
        b = LigaBericht.objects.get(pk=r.json()['id'])
        self.assertTrue(b.auszug.startswith('Wort Wort'))
        self.assertTrue(b.auszug.endswith('…'))

    def test_lesepfade_bereinigen_den_volltext_nicht_mehr(self):
        r = self.post_json(BASE, self.body(text=LANG, author='A'), self.leiter_a)
        b_id = r.json()['id']
        with mock.patch('homepage.liga_berichte._auszug', side_effect=AssertionError('Volltext bereinigt')):
            for url in (BASE, f'{BASE}/alle', f'{BASE}/{b_id}'):
                self.assertEqual(self.client.get(url).status_code, 200, url)
            self.assertEqual(self.get(f'{BASE}/verwaltung', self.admin).status_code, 200)

    def test_auszug_folgt_dem_text_beim_aendern(self):
        r = self.post_json(BASE, self.body(text='<p>Alt</p>', author='A'), self.leiter_a)
        b_id = r.json()['id']
        self.patch_json(f'{BASE}/{b_id}', {'text': '<p>Neuer Text</p>'}, self.leiter_a)
        self.assertEqual(LigaBericht.objects.get(pk=b_id).auszug, 'Neuer Text')
        self.assertEqual(self.client.get(f'{BASE}/{b_id}').json()['excerpt'], 'Neuer Text')

    def test_teaser_hat_weiter_vorrang(self):
        r = self.post_json(BASE, self.body(text=LANG, teaser='Der Teaser', author='A'), self.leiter_a)
        self.assertEqual(self.client.get(f'{BASE}/{r.json()["id"]}').json()['excerpt'], 'Der Teaser')

    def test_altbericht_ohne_gespeicherten_auszug_nutzt_die_berechnung(self):
        b = self.make(text=LANG)  # ORM-Anlage: auszug leer
        self.assertEqual(b.auszug, '')
        self.assertTrue(self.client.get(f'{BASE}/{b.id}').json()['excerpt'].startswith('Wort Wort'))


class AuszugMigrationTests(LigaBerichtBase):

    def _befuellen(self):
        migration = importlib.import_module('homepage.migrations.0007_ligabericht_auszug')
        migration.auszuege_befuellen(apps, None)

    def test_backfill_befuellt_leere_auszuege_idempotent(self):
        leer = self.make(text=LANG)
        gesetzt = self.make(text=LANG, auszug='Bleibt unverändert')
        self._befuellen()
        leer.refresh_from_db()
        gesetzt.refresh_from_db()
        self.assertTrue(leer.auszug.startswith('Wort Wort'))
        self.assertEqual(gesetzt.auszug, 'Bleibt unverändert')
        erster = leer.auszug
        self._befuellen()
        leer.refresh_from_db()
        self.assertEqual(leer.auszug, erster)


class PaginierungTests(LigaBerichtBase):

    def setUp(self):
        super().setUp()
        self.ids = [self.make(titel=f'B{i}', tage=-i).id for i in range(5)]  # B0 ist die neueste

    def test_limit_und_offset(self):
        r = self.client.get(f'{BASE}/alle?limit=2')
        self.assertEqual([b['id'] for b in r.json()], self.ids[:2])
        r = self.client.get(f'{BASE}/alle?limit=2&offset=2')
        self.assertEqual([b['id'] for b in r.json()], self.ids[2:4])
        self.assertEqual(self.client.get(f'{BASE}/alle?offset=10').json(), [])

    def test_ohne_parameter_alle_bis_zur_obergrenze(self):
        self.assertEqual(len(self.client.get(f'{BASE}/alle').json()), 5)

    def test_ungueltige_parameter_422(self):
        for query in ('limit=0', 'limit=201', 'offset=-1', 'limit=abc'):
            self.assertEqual(self.client.get(f'{BASE}/alle?{query}').status_code, 422, query)

    def test_filter_und_paginierung_kombinierbar(self):
        andere = self.make(liga=self.liga_b, titel='Andere')
        r = self.client.get(f'{BASE}/alle?league_id={self.liga_b.id}&limit=1')
        self.assertEqual([b['id'] for b in r.json()], [andere.id])


@override_settings(PUBLIC_RATE_LIMIT=4, PUBLIC_RATE_LIMIT_WINDOW=60, PUBLIC_RATE_LIMIT_WHITELIST=[])
class RateLimitTests(LigaBerichtBase):

    def setUp(self):
        super().setUp()
        cache.clear()
        caches['ratelimit'].clear()

    def _get(self, url, ip='10.0.0.7'):
        return self.client.get(url, REMOTE_ADDR=ip)

    def test_oeffentliche_liga_berichte_endpoints_sind_limitiert(self):
        b = self.make()
        for url in (BASE, f'{BASE}/alle', f'{BASE}/{b.id}', BASE):
            self.assertNotEqual(self._get(url).status_code, 429, url)
        r = self._get(BASE)
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r['Retry-After'], '60')

    def test_gilt_gemeinsam_mit_den_anderen_oeffentlichen_pfaden_und_je_ip(self):
        for _ in range(4):
            self._get('/api/public/ligen')
        self.assertEqual(self._get(BASE).status_code, 429)
        self.assertNotEqual(self._get(BASE, ip='10.0.0.8').status_code, 429)

    def test_news_und_startseite_sind_ebenfalls_limitiert(self):
        for _ in range(4):
            self._get('/api/homepage/config')
        self.assertEqual(self._get('/api/homepage/news').status_code, 429)

    def test_nicht_oeffentliche_pfade_bleiben_ungezaehlt(self):
        for _ in range(8):
            self.assertNotEqual(self._get('/api/auth/me').status_code, 429)

    @override_settings(PUBLIC_RATE_LIMIT_WHITELIST=['10.0.0.7'])
    def test_whitelist_gilt_auch_hier(self):
        for _ in range(8):
            self.assertNotEqual(self._get(BASE).status_code, 429)
