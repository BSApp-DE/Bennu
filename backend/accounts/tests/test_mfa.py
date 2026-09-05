"""Tests für den MFA-Flow: Mail-OTP, TOTP-Setup/-Verify/-Delete."""
import pyotp
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings

from accounts.models import UserTOTP
from tests_base import BaseAPITestCase

User = get_user_model()

LOGIN_URL = '/api/auth/login'
MFA_VERIFY_URL = '/api/auth/mfa/verify'
MFA_RESEND_URL = '/api/auth/mfa/resend'
TOTP_STATUS_URL = '/api/auth/mfa/totp'
TOTP_SETUP_URL = '/api/auth/mfa/totp/setup'
TOTP_CONFIRM_URL = '/api/auth/mfa/totp/confirm'


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class MailOTPTests(BaseAPITestCase):
    """Login-Flow mit Mail-OTP (kein TOTP eingerichtet, aber E-Mail vorhanden)."""

    def setUp(self):
        super().setUp()
        self.user = self.make_user('mailmfa', 'Testpass123!')  # make_user setzt immer E-Mail

    def _login_and_get_mfa_token(self):
        r = self.post_json(LOGIN_URL, {'username': 'mailmfa', 'password': 'Testpass123!'})
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertTrue(data['mfa_required'])
        self.assertEqual(data['method'], 'mail')
        self.assertIsNone(data['access'])
        self.assertNotIn('refresh_token', r.cookies)
        return data['mfa_token']

    def _get_mail_code(self):
        """Liest den gespeicherten OTP-Code direkt aus dem Cache."""
        mail_data = cache.get(f'mfa_mail:{self.user.id}')
        self.assertIsNotNone(mail_data)
        return mail_data['code']

    def test_login_triggers_mail_otp(self):
        self._login_and_get_mfa_token()

    def test_mfa_verify_mail_success(self):
        mfa_token = self._login_and_get_mfa_token()
        code = self._get_mail_code()
        r = self.post_json(MFA_VERIFY_URL, {'mfa_token': mfa_token, 'code': code})
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.json())
        self.assertIn('refresh_token', r.cookies)

    def test_mfa_verify_wrong_code(self):
        mfa_token = self._login_and_get_mfa_token()
        r = self.post_json(MFA_VERIFY_URL, {'mfa_token': mfa_token, 'code': '000000'})
        self.assertEqual(r.status_code, 401)
        self.assertNotIn('refresh_token', r.cookies)

    def test_mfa_verify_invalid_token(self):
        r = self.post_json(MFA_VERIFY_URL, {'mfa_token': 'invalid-token', 'code': '123456'})
        self.assertEqual(r.status_code, 400)

    def test_mfa_resend(self):
        mfa_token = self._login_and_get_mfa_token()
        old_code = self._get_mail_code()
        r = self.post_json(MFA_RESEND_URL, {'mfa_token': mfa_token})
        self.assertEqual(r.status_code, 204)
        # Neuer Code wurde gesetzt
        new_code = self._get_mail_code()
        self.assertIsNotNone(new_code)
        # Code könnte derselbe sein (zufällig), aber der Cache-Eintrag wurde erneuert
        r2 = self.post_json(MFA_VERIFY_URL, {'mfa_token': mfa_token, 'code': new_code})
        self.assertEqual(r2.status_code, 200)

    def test_mfa_resend_invalid_token(self):
        r = self.post_json(MFA_RESEND_URL, {'mfa_token': 'bogus'})
        self.assertEqual(r.status_code, 400)

    def test_login_no_email_skips_mfa(self):
        """User ohne E-Mail und ohne TOTP → direkter Login."""
        User.objects.create_user('noemailuser', email='', password='Testpass123!')
        r = self.post_json(LOGIN_URL, {'username': 'noemailuser', 'password': 'Testpass123!'})
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertFalse(data['mfa_required'])
        self.assertIsNotNone(data['access'])
        self.assertIn('refresh_token', r.cookies)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class TOTPFlowTests(BaseAPITestCase):
    """Login-Flow mit TOTP als zweitem Faktor."""

    def setUp(self):
        super().setUp()
        self.user = self.make_user('totpuser', 'Testpass123!')
        self.secret = pyotp.random_base32()
        UserTOTP.objects.create(user=self.user, secret=self.secret, is_active=True)

    def _login_and_get_mfa_token(self):
        r = self.post_json(LOGIN_URL, {'username': 'totpuser', 'password': 'Testpass123!'})
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertTrue(data['mfa_required'])
        self.assertEqual(data['method'], 'totp')
        return data['mfa_token']

    def test_login_triggers_totp(self):
        self._login_and_get_mfa_token()

    def test_mfa_verify_totp_success(self):
        mfa_token = self._login_and_get_mfa_token()
        code = pyotp.TOTP(self.secret).now()
        r = self.post_json(MFA_VERIFY_URL, {'mfa_token': mfa_token, 'code': code})
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.json())
        self.assertIn('refresh_token', r.cookies)

    def test_mfa_verify_totp_wrong_code(self):
        mfa_token = self._login_and_get_mfa_token()
        r = self.post_json(MFA_VERIFY_URL, {'mfa_token': mfa_token, 'code': '000000'})
        self.assertEqual(r.status_code, 401)
        self.assertNotIn('refresh_token', r.cookies)

    def test_totp_takes_priority_over_mail(self):
        """Wenn TOTP aktiv → method=totp, keine Mail wird gesendet."""
        import django.core.mail
        mfa_token = self._login_and_get_mfa_token()
        self.assertEqual(len(django.core.mail.outbox), 0)


class TOTPSetupTests(BaseAPITestCase):
    """TOTP einrichten, bestätigen und löschen."""

    def setUp(self):
        super().setUp()
        self.user = self.make_user('setupuser', 'Testpass123!')

    def test_totp_status_inactive(self):
        r = self.get(TOTP_STATUS_URL, user=self.user)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()['is_active'])

    def test_totp_setup_returns_qr(self):
        r = self.post_json(TOTP_SETUP_URL, {}, user=self.user)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIn('secret', data)
        self.assertIn('provisioning_uri', data)
        self.assertIn('qr_b64', data)
        self.assertTrue(data['qr_b64'].startswith('data:image/png;base64,'))
        self.assertIn('otpauth://totp/', data['provisioning_uri'])

    def test_totp_confirm_valid_code(self):
        # Setup
        r = self.post_json(TOTP_SETUP_URL, {}, user=self.user)
        secret = r.json()['secret']
        # Confirm
        code = pyotp.TOTP(secret).now()
        r2 = self.post_json(TOTP_CONFIRM_URL, {'code': code}, user=self.user)
        self.assertEqual(r2.status_code, 204)
        # Status prüfen
        r3 = self.get(TOTP_STATUS_URL, user=self.user)
        self.assertTrue(r3.json()['is_active'])

    def test_totp_confirm_invalid_code(self):
        self.post_json(TOTP_SETUP_URL, {}, user=self.user)
        r = self.post_json(TOTP_CONFIRM_URL, {'code': '000000'}, user=self.user)
        self.assertEqual(r.status_code, 400)
        # Status unverändert
        r2 = self.get(TOTP_STATUS_URL, user=self.user)
        self.assertFalse(r2.json()['is_active'])

    def test_totp_delete(self):
        # Aktivieren
        r = self.post_json(TOTP_SETUP_URL, {}, user=self.user)
        code = pyotp.TOTP(r.json()['secret']).now()
        self.post_json(TOTP_CONFIRM_URL, {'code': code}, user=self.user)
        # Löschen (Issue #30 — verlangt Passwort-Bestätigung)
        r2 = self.delete(TOTP_STATUS_URL, user=self.user, data={'current_password': 'Testpass123!'})
        self.assertEqual(r2.status_code, 204)
        # Status prüfen
        r3 = self.get(TOTP_STATUS_URL, user=self.user)
        self.assertFalse(r3.json()['is_active'])

    def test_totp_delete_without_password_rejected(self):
        r = self.post_json(TOTP_SETUP_URL, {}, user=self.user)
        code = pyotp.TOTP(r.json()['secret']).now()
        self.post_json(TOTP_CONFIRM_URL, {'code': code}, user=self.user)
        r2 = self.delete(TOTP_STATUS_URL, user=self.user, data={'current_password': 'falsches-passwort'})
        self.assertEqual(r2.status_code, 400)
        r3 = self.get(TOTP_STATUS_URL, user=self.user)
        self.assertTrue(r3.json()['is_active'])

    def test_totp_setup_when_already_active_rejected(self):
        r = self.post_json(TOTP_SETUP_URL, {}, user=self.user)
        code = pyotp.TOTP(r.json()['secret']).now()
        self.post_json(TOTP_CONFIRM_URL, {'code': code}, user=self.user)
        r2 = self.post_json(TOTP_SETUP_URL, {}, user=self.user)
        self.assertEqual(r2.status_code, 409)

    def test_totp_status_unauthenticated(self):
        r = self.get(TOTP_STATUS_URL)
        self.assertEqual(r.status_code, 401)
