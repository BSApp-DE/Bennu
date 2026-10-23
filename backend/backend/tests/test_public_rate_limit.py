"""Issue #122 — Rate-Limit für /api/public/*."""
from django.core.cache import cache
from django.test import TestCase, override_settings

URL = '/api/public/ligen'


@override_settings(PUBLIC_RATE_LIMIT=5, PUBLIC_RATE_LIMIT_WINDOW=60, PUBLIC_RATE_LIMIT_WHITELIST=[])
class PublicRateLimitTests(TestCase):
    def setUp(self):
        cache.clear()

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
