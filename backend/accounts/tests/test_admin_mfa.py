"""Tests für AdminMFAMiddleware und die admin_mfa_verify-View (Django-Admin-MFA)."""
import pyotp
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings

from accounts.models import UserTOTP
from tests_base import BaseAPITestCase

User = get_user_model()

MFA_VERIFY_URL = '/django-admin/mfa-verify/'
ADMIN_INDEX_URL = '/django-admin/'


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class AdminMFAMiddlewareTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_staff('adminstaff')

    def test_unauthenticated_kein_redirect_durch_middleware(self):
        # Anonyme Requests werden von der Middleware durchgelassen (Admin-Login übernimmt)
        r = self.client.get(ADMIN_INDEX_URL)
        self.assertNotIn('/mfa-verify/', r.headers.get('Location', ''))

    def test_authenticated_ohne_mfa_verified_wird_umgeleitet(self):
        self.client.force_login(self.staff)
        r = self.client.get(ADMIN_INDEX_URL)
        self.assertEqual(r.status_code, 302)
        self.assertIn('/django-admin/mfa-verify/', r.headers['Location'])

    def test_exempt_pfade_werden_nicht_umgeleitet(self):
        # Die Login-Seite leitet eingeloggte Staff-User selbst zur Admin-Startseite um (Django-Verhalten) —
        # entscheidend ist, dass UNSERE Middleware sie nicht zusätzlich zur MFA-Seite umleitet.
        self.client.force_login(self.staff)
        r = self.client.get('/django-admin/login/')
        self.assertNotIn('/mfa-verify/', r.headers.get('Location', ''))

    def test_nach_admin_mfa_verified_kein_redirect_mehr(self):
        self.client.force_login(self.staff)
        session = self.client.session
        session['admin_mfa_verified'] = True
        session.save()
        r = self.client.get(ADMIN_INDEX_URL)
        self.assertEqual(r.status_code, 200)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class AdminMFAVerifyViewTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_staff('adminstaff')

    def test_nicht_eingeloggt_redirect_zu_login(self):
        r = self.client.get(MFA_VERIFY_URL)
        self.assertEqual(r.status_code, 302)
        self.assertIn('/django-admin/login/', r.headers['Location'])

    def test_user_ohne_totp_und_email_wird_durchgelassen(self):
        # make_user() setzt immer eine E-Mail → direkt über create_user ohne E-Mail anlegen
        user = User.objects.create_user('kein_mfa', email='', password='Testpass123!')
        self.client.force_login(user)
        r = self.client.get(MFA_VERIFY_URL, follow=False)
        self.assertEqual(r.status_code, 302)
        session = self.client.session
        self.assertTrue(session.get('admin_mfa_verified'))

    def test_get_zeigt_totp_formular(self):
        UserTOTP.objects.create(user=self.staff, secret=pyotp.random_base32(), is_active=True)
        self.client.force_login(self.staff)
        r = self.client.get(MFA_VERIFY_URL)
        self.assertEqual(r.status_code, 200)
        self.assertIn('Authenticator', r.content.decode())

    def test_totp_code_korrekt(self):
        secret = pyotp.random_base32()
        UserTOTP.objects.create(user=self.staff, secret=secret, is_active=True)
        self.client.force_login(self.staff)
        code = pyotp.TOTP(secret).now()
        r = self.client.post(MFA_VERIFY_URL, {'code': code})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers['Location'], '/django-admin/')
        session = self.client.session
        self.assertTrue(session.get('admin_mfa_verified'))

    def test_totp_code_falsch(self):
        secret = pyotp.random_base32()
        UserTOTP.objects.create(user=self.staff, secret=secret, is_active=True)
        self.client.force_login(self.staff)
        r = self.client.post(MFA_VERIFY_URL, {'code': '000000'})
        self.assertEqual(r.status_code, 200)
        self.assertIn('Ungültiger Code', r.content.decode())
        session = self.client.session
        self.assertFalse(session.get('admin_mfa_verified'))

    def test_mail_otp_wird_bei_get_versendet(self):
        self.client.force_login(self.staff)
        r = self.client.get(MFA_VERIFY_URL)
        self.assertEqual(r.status_code, 200)
        mail_data = cache.get(f'mfa_mail:{self.staff.id}')
        self.assertIsNotNone(mail_data)
        self.assertIn(self.staff.email, r.content.decode())

    def test_mail_otp_code_korrekt(self):
        self.client.force_login(self.staff)
        self.client.get(MFA_VERIFY_URL)
        mail_data = cache.get(f'mfa_mail:{self.staff.id}')
        r = self.client.post(MFA_VERIFY_URL, {'code': mail_data['code']})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers['Location'], '/django-admin/')
        session = self.client.session
        self.assertTrue(session.get('admin_mfa_verified'))

    def test_mail_otp_code_falsch(self):
        self.client.force_login(self.staff)
        self.client.get(MFA_VERIFY_URL)
        r = self.client.post(MFA_VERIFY_URL, {'code': '000000'})
        self.assertEqual(r.status_code, 200)
        self.assertIn('Ungültiger Code', r.content.decode())

    def test_mail_otp_resend_erzeugt_neuen_token(self):
        self.client.force_login(self.staff)
        self.client.get(MFA_VERIFY_URL)
        old_token = self.client.session.get('admin_mfa_token')
        r = self.client.get(MFA_VERIFY_URL, {'resend': '1'})
        self.assertEqual(r.status_code, 200)
        new_token = self.client.session.get('admin_mfa_token')
        self.assertIsNotNone(new_token)
        self.assertNotEqual(old_token, new_token)

    def test_next_url_wird_nach_erfolg_verwendet(self):
        secret = pyotp.random_base32()
        UserTOTP.objects.create(user=self.staff, secret=secret, is_active=True)
        self.client.force_login(self.staff)
        code = pyotp.TOTP(secret).now()
        r = self.client.post(f'{MFA_VERIFY_URL}?next=/django-admin/auth/', {'code': code})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers['Location'], '/django-admin/auth/')
