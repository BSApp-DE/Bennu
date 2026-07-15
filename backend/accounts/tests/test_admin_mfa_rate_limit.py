"""Regressionstests: Rate-Limiting für den Django-Admin-MFA-Verify (Issue #110).

Vorher konnte der 6-stellige TOTP-/Mail-OTP-Code im Django-Admin ohne
serverseitige Sperre beliebig oft geraten werden. Diese Tests stellen sicher,
dass nach 5 Fehlversuchen (dieselbe Schwelle wie im API-Flow) weitere
Versuche — auch mit dem korrekten Code — abgelehnt werden, und dass sich
die Sperre nicht durch einen erneuten Seitenaufruf (neuer Mail-OTP-Token)
umgehen lässt.

Der Rate-Limit-Key ist an eine pro Admin-Session einmalig generierte,
zufällige ID gebunden (nicht an die User-ID) — das hält den Zähler über
Resend/Reload innerhalb derselben Session stabil, ohne dass er (wie eine
frühere, verworfene Variante) prozessweit über die gesamte Testsuite hinweg
zwischen unabhängigen Test-Sessions weiterzählt.
"""
import pyotp
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings

from accounts.models import UserTOTP
from tests_base import BaseAPITestCase

User = get_user_model()

MFA_VERIFY_URL = '/django-admin/mfa-verify/'


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class AdminMFATotpRateLimitTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff('totpstaff')
        self.secret = pyotp.random_base32()
        UserTOTP.objects.create(user=self.staff, secret=self.secret, is_active=True)
        self.client.force_login(self.staff)

    def test_locked_out_after_five_failures(self):
        for _ in range(5):
            r = self.client.post(MFA_VERIFY_URL, {'code': '000000'})
            self.assertEqual(r.status_code, 200)
            self.assertIn('Ungültiger Code', r.content.decode())

        # 6. Versuch -> gesperrt, selbst mit korrektem Code
        code = pyotp.TOTP(self.secret).now()
        r = self.client.post(MFA_VERIFY_URL, {'code': code})
        self.assertEqual(r.status_code, 200)
        self.assertIn('Zu viele Versuche', r.content.decode())
        session = self.client.session
        self.assertFalse(session.get('admin_mfa_verified'))

    def test_lockout_survives_page_reload(self):
        for _ in range(5):
            self.client.post(MFA_VERIFY_URL, {'code': '000000'})

        # Erneuter GET-Aufruf (z.B. Browser-Reload) darf die Sperre nicht zurücksetzen
        self.client.get(MFA_VERIFY_URL)
        code = pyotp.TOTP(self.secret).now()
        r = self.client.post(MFA_VERIFY_URL, {'code': code})
        self.assertIn('Zu viele Versuche', r.content.decode())

    def test_two_failures_still_allow_success(self):
        # Zwei Fehlversuche dürfen den 3. (korrekten) Versuch nicht vorzeitig sperren
        self.client.post(MFA_VERIFY_URL, {'code': '000000'})
        self.client.post(MFA_VERIFY_URL, {'code': '000000'})

        code = pyotp.TOTP(self.secret).now()
        r = self.client.post(MFA_VERIFY_URL, {'code': code})
        self.assertEqual(r.status_code, 302)
        session = self.client.session
        self.assertTrue(session.get('admin_mfa_verified'))


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class AdminMFAMailRateLimitTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff('mailstaff')
        self.client.force_login(self.staff)
        self.client.get(MFA_VERIFY_URL)  # sendet initialen Mail-OTP

    def test_locked_out_after_five_failures(self):
        for _ in range(5):
            r = self.client.post(MFA_VERIFY_URL, {'code': '000000'})
            self.assertEqual(r.status_code, 200)
            self.assertIn('Ungültiger Code', r.content.decode())

        mail_data = cache.get(f'mfa_mail:{self.staff.id}')
        r = self.client.post(MFA_VERIFY_URL, {'code': mail_data['code']})
        self.assertEqual(r.status_code, 200)
        self.assertIn('Zu viele Versuche', r.content.decode())
        session = self.client.session
        self.assertFalse(session.get('admin_mfa_verified'))

    def test_lockout_survives_resend(self):
        for _ in range(5):
            self.client.post(MFA_VERIFY_URL, {'code': '000000'})

        # Resend erzeugt einen neuen mfa_token/Mail-Code -> Sperre bleibt trotzdem bestehen,
        # da der Rate-Limit-Key an die Session gebunden ist, nicht an den rotierenden Token
        self.client.get(MFA_VERIFY_URL, {'resend': '1'})
        mail_data = cache.get(f'mfa_mail:{self.staff.id}')
        r = self.client.post(MFA_VERIFY_URL, {'code': mail_data['code']})
        self.assertIn('Zu viele Versuche', r.content.decode())

    def test_two_failures_still_allow_success(self):
        # Zwei Fehlversuche dürfen den 3. (korrekten) Versuch nicht vorzeitig sperren
        self.client.post(MFA_VERIFY_URL, {'code': '000000'})
        self.client.post(MFA_VERIFY_URL, {'code': '000000'})

        mail_data = cache.get(f'mfa_mail:{self.staff.id}')
        r = self.client.post(MFA_VERIFY_URL, {'code': mail_data['code']})
        self.assertEqual(r.status_code, 302)
        session = self.client.session
        self.assertTrue(session.get('admin_mfa_verified'))
