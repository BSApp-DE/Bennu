"""Tests für Issue #1: DEBUG-gated Debug-Endpoint, der Playwright-E2E-Tests den aktuell
gültigen MFA-Code liefert (TOTP live berechnet, Mail-OTP aus dem Cache).

Issue #19: zusätzlich hart auf `e2e_`-Präfix gegatet + Rate-Limit, damit der Endpoint in
DEBUG-Umgebungen mit produktionsnahen Daten kein MFA-Bypass-Oracle für beliebige Accounts
ist. Test-Usernamen sind daher `e2e_`-präfigiert (Freigabe erteilt am 2026-08-27)."""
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
        # Rate-Limit-Zähler (Issue #19) leben im Cache, nicht in der Test-DB — ohne
        # cache.clear() würden sich Zähler über Testmethoden hinweg akkumulieren, da alle
        # Requests im Test-Client von derselben Client-IP kommen.
        cache.clear()
        self.totp_user = self.make_user('e2e_debugtotp', 'Testpass123!', email='')
        self.secret = pyotp.random_base32()
        UserTOTP.objects.create(user=self.totp_user, secret=self.secret, is_active=True)

        self.mail_user = self.make_user('e2e_debugmail', 'Testpass123!')  # make_user setzt E-Mail

    @override_settings(DEBUG=False)
    def test_404_wenn_debug_false(self):
        """Nicht-Debug-Umgebungen (Produktion) dürfen den Endpoint nicht erreichen können."""
        r = self.get(f'{DEBUG_CODE_URL}?username=e2e_debugtotp')
        self.assertEqual(r.status_code, 404)

    @override_settings(DEBUG=True)
    def test_liefert_aktuellen_totp_code(self):
        r = self.get(f'{DEBUG_CODE_URL}?username=e2e_debugtotp')
        self.assertEqual(r.status_code, 200)
        code = r.json()['code']
        self.assertEqual(code, pyotp.TOTP(self.secret).now())
        # Der gelieferte Code muss tatsächlich gegen /mfa/verify funktionieren.
        login = self.post_json(LOGIN_URL, {'username': 'e2e_debugtotp', 'password': 'Testpass123!'})
        mfa_token = login.json()['mfa_token']
        verify = self.post_json('/api/auth/mfa/verify', {'mfa_token': mfa_token, 'code': code})
        self.assertEqual(verify.status_code, 200)

    @override_settings(DEBUG=True)
    def test_liefert_aktuellen_mail_code(self):
        login = self.post_json(LOGIN_URL, {'username': 'e2e_debugmail', 'password': 'Testpass123!'})
        self.assertEqual(login.json()['method'], 'mail')
        mfa_token = login.json()['mfa_token']

        r = self.get(f'{DEBUG_CODE_URL}?username=e2e_debugmail')
        self.assertEqual(r.status_code, 200)
        code = r.json()['code']
        expected = cache.get(f'mfa_mail:{self.mail_user.id}')['code']
        self.assertEqual(code, expected)

        verify = self.post_json('/api/auth/mfa/verify', {'mfa_token': mfa_token, 'code': code})
        self.assertEqual(verify.status_code, 200)

    @override_settings(DEBUG=True)
    def test_kein_pending_mail_code_liefert_null(self):
        """User hat E-Mail, aber es wurde noch kein Login/OTP-Versand ausgelöst."""
        r = self.get(f'{DEBUG_CODE_URL}?username=e2e_debugmail')
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json()['code'])

    @override_settings(DEBUG=True)
    def test_unbekannter_user_404(self):
        r = self.get(f'{DEBUG_CODE_URL}?username=e2e_does-not-exist')
        self.assertEqual(r.status_code, 404)

    @override_settings(DEBUG=True)
    def test_nicht_e2e_praefix_404_trotz_gueltigem_user(self):
        """Issue #19: ein DEBUG-User ohne `e2e_`-Präfix (z.B. ein echter Staging-Account)
        darf über diesen Endpoint nicht erreichbar sein, auch wenn er existiert und MFA
        aktiv hat — sonst wäre der Endpoint ein MFA-Bypass-Oracle für beliebige Accounts."""
        real_user = self.make_user('admin', 'Testpass123!', email='')
        UserTOTP.objects.create(user=real_user, secret=pyotp.random_base32(), is_active=True)
        r = self.get(f'{DEBUG_CODE_URL}?username=admin')
        self.assertEqual(r.status_code, 404)

    @override_settings(DEBUG=True)
    def test_rate_limit_greift(self):
        """Issue #19: nach zu vielen Anfragen von derselben IP wird der Endpoint gedrosselt,
        unabhängig davon ob die einzelnen Anfragen erfolgreich waren."""
        from accounts.api import _MFA_DEBUG_RATE_LIMIT

        for _ in range(_MFA_DEBUG_RATE_LIMIT):
            r = self.get(f'{DEBUG_CODE_URL}?username=e2e_debugtotp')
            self.assertEqual(r.status_code, 200)
        r = self.get(f'{DEBUG_CODE_URL}?username=e2e_debugtotp')
        self.assertEqual(r.status_code, 429)
