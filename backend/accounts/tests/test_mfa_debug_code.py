"""Tests für Issue #1: DEBUG-gated Debug-Endpoint, der Playwright-E2E-Tests den aktuell
gültigen MFA-Code liefert (TOTP live berechnet, Mail-OTP aus dem Cache)."""
import pyotp
from django.core.cache import cache
from django.test import override_settings

from accounts.models import UserTOTP
from tests_base import BaseAPITestCase

DEBUG_CODE_URL = '/api/auth/mfa/debug-code'
LOGIN_URL = '/api/auth/login'


class MFADebugCodeTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.totp_user = self.make_user('debugtotp', 'Testpass123!', email='')
        self.secret = pyotp.random_base32()
        UserTOTP.objects.create(user=self.totp_user, secret=self.secret, is_active=True)

        self.mail_user = self.make_user('debugmail', 'Testpass123!')  # make_user setzt E-Mail

    @override_settings(DEBUG=False)
    def test_404_wenn_debug_false(self):
        """Nicht-Debug-Umgebungen (Produktion) dürfen den Endpoint nicht erreichen können."""
        r = self.get(f'{DEBUG_CODE_URL}?username=debugtotp')
        self.assertEqual(r.status_code, 404)

    @override_settings(DEBUG=True)
    def test_liefert_aktuellen_totp_code(self):
        r = self.get(f'{DEBUG_CODE_URL}?username=debugtotp')
        self.assertEqual(r.status_code, 200)
        code = r.json()['code']
        self.assertEqual(code, pyotp.TOTP(self.secret).now())
        # Der gelieferte Code muss tatsächlich gegen /mfa/verify funktionieren.
        login = self.post_json(LOGIN_URL, {'username': 'debugtotp', 'password': 'Testpass123!'})
        mfa_token = login.json()['mfa_token']
        verify = self.post_json('/api/auth/mfa/verify', {'mfa_token': mfa_token, 'code': code})
        self.assertEqual(verify.status_code, 200)

    @override_settings(DEBUG=True)
    def test_liefert_aktuellen_mail_code(self):
        login = self.post_json(LOGIN_URL, {'username': 'debugmail', 'password': 'Testpass123!'})
        self.assertEqual(login.json()['method'], 'mail')
        mfa_token = login.json()['mfa_token']

        r = self.get(f'{DEBUG_CODE_URL}?username=debugmail')
        self.assertEqual(r.status_code, 200)
        code = r.json()['code']
        expected = cache.get(f'mfa_mail:{self.mail_user.id}')['code']
        self.assertEqual(code, expected)

        verify = self.post_json('/api/auth/mfa/verify', {'mfa_token': mfa_token, 'code': code})
        self.assertEqual(verify.status_code, 200)

    @override_settings(DEBUG=True)
    def test_kein_pending_mail_code_liefert_null(self):
        """User hat E-Mail, aber es wurde noch kein Login/OTP-Versand ausgelöst."""
        r = self.get(f'{DEBUG_CODE_URL}?username=debugmail')
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json()['code'])

    @override_settings(DEBUG=True)
    def test_unbekannter_user_404(self):
        r = self.get(f'{DEBUG_CODE_URL}?username=does-not-exist')
        self.assertEqual(r.status_code, 404)
