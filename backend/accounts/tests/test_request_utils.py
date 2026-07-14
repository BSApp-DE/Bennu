"""Regressionstests: X-Forwarded-For darf das IP-basierte Rate-Limiting nicht
clientseitig umgehbar machen (Issue #108).

X-Forwarded-For wird vom Client selbst gesendet und vom eigenen Reverse-Proxy
nur angehängt, nie ersetzt. get_client_ip() darf daher nicht den linkesten
(client-kontrollierten), sondern muss den von rechts gezählten, vom eigenen
Proxy gesetzten Eintrag verwenden.
"""
import json

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings

from backend.request_utils import get_client_ip
from tests_base import BaseAPITestCase

User = get_user_model()

LOGIN_URL = '/api/auth/login'


class GetClientIpTests(TestCase):

    def setUp(self):
        self.factory = RequestFactory()

    def test_no_forwarded_header_uses_remote_addr(self):
        request = self.factory.post('/', REMOTE_ADDR='10.0.0.5')
        self.assertEqual(get_client_ip(request), '10.0.0.5')

    def test_single_hop_uses_forwarded_value(self):
        # Genau ein Reverse-Proxy (Default TRUSTED_PROXY_HOPS=1) hat diese IP angehängt
        request = self.factory.post('/', HTTP_X_FORWARDED_FOR='203.0.113.7', REMOTE_ADDR='127.0.0.1')
        self.assertEqual(get_client_ip(request), '203.0.113.7')

    def test_client_spoofed_prefix_is_ignored(self):
        # Angreifer schickt beliebig viele erfundene Werte voran — nur der
        # rechteste (vom eigenen Proxy angehängte) Wert zählt.
        forwarded = '1.1.1.1, 2.2.2.2, 9.9.9.9, 203.0.113.7'
        request = self.factory.post('/', HTTP_X_FORWARDED_FOR=forwarded, REMOTE_ADDR='127.0.0.1')
        self.assertEqual(get_client_ip(request), '203.0.113.7')

    @override_settings(TRUSTED_PROXY_HOPS=2)
    def test_multiple_trusted_hops_configurable(self):
        forwarded = '1.1.1.1, 203.0.113.7, 198.51.100.9'
        request = self.factory.post('/', HTTP_X_FORWARDED_FOR=forwarded, REMOTE_ADDR='127.0.0.1')
        self.assertEqual(get_client_ip(request), '203.0.113.7')


class LoginRateLimitSpoofingTests(BaseAPITestCase):
    """Stellt sicher, dass das Login-Rate-Limit nicht per rotierendem XFF-Präfix umgangen wird."""

    def setUp(self):
        super().setUp()
        cache.clear()
        self.user = self.make_user('xffvictim', 'Testpass123!')

    def _attempt(self, spoofed_prefix):
        forwarded = f'{spoofed_prefix}, 203.0.113.7'
        return self.client.post(
            LOGIN_URL,
            data=json.dumps({'username': 'xffvictim', 'password': 'wrong'}),
            content_type='application/json',
            HTTP_X_FORWARDED_FOR=forwarded,
        )

    def test_rotating_spoofed_prefix_does_not_bypass_rate_limit(self):
        # 10 Fehlversuche mit jeweils komplett unterschiedlichem, frei erfundenem
        # linkem XFF-Wert — der rechte (vertrauenswürdige) Teil bleibt identisch.
        for i in range(10):
            r = self._attempt(f'attacker-{i}')
            self.assertEqual(r.status_code, 401)

        # 11. Versuch muss geblockt werden, obwohl wieder ein neuer Präfix kommt
        blocked = self._attempt('attacker-fresh')
        self.assertEqual(blocked.status_code, 429)

    def test_different_real_client_gets_own_bucket(self):
        for i in range(10):
            r = self.client.post(
                LOGIN_URL,
                data=json.dumps({'username': 'xffvictim', 'password': 'wrong'}),
                content_type='application/json',
                HTTP_X_FORWARDED_FOR='198.51.100.9',
            )
            self.assertEqual(r.status_code, 401)

        # anderer (vertrauenswürdiger) Absender ist von der Sperre nicht betroffen
        other_client = self.client.post(
            LOGIN_URL,
            data=json.dumps({'username': 'xffvictim', 'password': 'wrong'}),
            content_type='application/json',
            HTTP_X_FORWARDED_FOR='203.0.113.7',
        )
        self.assertEqual(other_client.status_code, 401)
