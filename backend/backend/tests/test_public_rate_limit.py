"""Issue #122 — Rate-Limit für /api/public/*."""
from unittest import mock

from django.core.cache import cache, caches
from django.core.management import call_command
from django.test import TestCase, override_settings

URL = '/api/public/ligen'


@override_settings(PUBLIC_RATE_LIMIT=5, PUBLIC_RATE_LIMIT_WINDOW=60, PUBLIC_RATE_LIMIT_WHITELIST=[])
class PublicRateLimitTests(TestCase):
    def setUp(self):
        cache.clear()
        caches['ratelimit'].clear()

    def _get(self, ip='10.0.0.1', url=URL):
        return self.client.get(url, REMOTE_ADDR=ip)

    def test_limit_ueberschritten_gibt_429(self):
        for _ in range(5):
            self.assertNotEqual(self._get().status_code, 429)
        r = self._get()
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r['Retry-After'], '60')

    def test_limit_gilt_je_ip(self):
        for _ in range(6):
            self._get('10.0.0.1')
        self.assertNotEqual(self._get('10.0.0.2').status_code, 429)

    def test_nicht_oeffentliche_pfade_ungezaehlt(self):
        for _ in range(10):
            self.assertNotEqual(self._get(url='/api/auth/me').status_code, 429)

    @override_settings(PUBLIC_RATE_LIMIT_WHITELIST=['10.0.0.1', '192.168.5.0/24'])
    def test_whitelist_ip_und_cidr_ohne_limit(self):
        for ip in ('10.0.0.1', '192.168.5.77'):
            for _ in range(10):
                self.assertNotEqual(self._get(ip).status_code, 429)
        for _ in range(6):
            r = self._get('10.0.0.9')
        self.assertEqual(r.status_code, 429)

    @override_settings(PUBLIC_RATE_LIMIT=0)
    def test_limit_null_deaktiviert(self):
        for _ in range(10):
            self.assertNotEqual(self._get().status_code, 429)

    def test_nachrichten_public_endpoint_ebenfalls_begrenzt(self):
        for _ in range(5):
            self._get(url='/api/public/zugang-anfragen/captcha')
        self.assertEqual(self._get(url='/api/public/zugang-anfragen/captcha').status_code, 429)

    def test_besucherzaehler_beruehren_default_cache_nicht(self):
        cache.set('login_fail:1.2.3.4', 3, timeout=600)
        for i in range(50):
            self._get(f'10.1.{i}.1')
        self.assertEqual(cache.get('login_fail:1.2.3.4'), 3)

    def test_ipv6_wird_je_64_praefix_gezaehlt(self):
        for i in range(5):
            self._get(f'2001:db8:0:1::{i + 1}')
        self.assertEqual(self._get('2001:db8:0:1:ffff::9').status_code, 429)
        self.assertNotEqual(self._get('2001:db8:0:2::1').status_code, 429)


DB_CACHES = {
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'rl168-default'},
    'ratelimit': {'BACKEND': 'django.core.cache.backends.db.DatabaseCache', 'LOCATION': 'rl168_cache'},
}


@override_settings(
    PUBLIC_RATE_LIMIT=5, PUBLIC_RATE_LIMIT_WINDOW=60, PUBLIC_RATE_LIMIT_WHITELIST=[], CACHES=DB_CACHES
)
class PublicRateLimitDatabaseCacheTests(TestCase):
    """Issue #168 — beim DatabaseCache verlängert incr() die Lebensdauer; Zähler lief bei Dauerlast nie ab."""

    databases = {'default'}

    def setUp(self):
        call_command('createcachetable', 'rl168_cache', verbosity=0)
        caches['ratelimit'].clear()

    def _get(self, now):
        with mock.patch('backend.request_utils.time', mock.Mock(time=lambda: now), create=True):
            return self.client.get(URL, REMOTE_ADDR='10.0.0.1')

    def test_dauerlast_wird_im_naechsten_fenster_wieder_zugelassen(self):
        for i in range(20):  # weit über dem Limit, auch abgewiesene Requests laufen weiter
            self._get(6000 + i)
        self.assertEqual(self._get(6030).status_code, 429)
        # Nächstes 60-s-Fenster: frischer Zähler, trotz ununterbrochener Anfragen zuvor
        self.assertNotEqual(self._get(6060).status_code, 429)
