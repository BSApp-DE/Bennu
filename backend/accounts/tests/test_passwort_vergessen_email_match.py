from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import override_settings

from accounts.models import PasswortResetToken
from tests_base import BaseAPITestCase

User = get_user_model()
URL = '/api/auth/passwort-vergessen'


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class PasswortVergessenEmailMatchTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        cache.clear()
        self.user = self.make_user('vergesslich', email='Vergesslich@Example.de')

    def test_email_ohne_beachtung_der_gross_kleinschreibung(self):
        r = self.post_json(URL, {'email': 'vergesslich@example.de'})
        self.assertEqual(r.status_code, 204)
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(PasswortResetToken.objects.filter(user=self.user).exists())

    def test_email_mit_leerzeichen(self):
        r = self.post_json(URL, {'email': '  Vergesslich@Example.de '})
        self.assertEqual(r.status_code, 204)
        self.assertEqual(len(mail.outbox), 1)

    def test_admin_mit_gleicher_adresse_verdraengt_user_nicht(self):
        User.objects.create_user(
            username='aadmin', email='vergesslich@example.de', password='Testpass123!', is_staff=True,
        )
        r = self.post_json(URL, {'email': 'vergesslich@example.de'})
        self.assertEqual(r.status_code, 204)
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(PasswortResetToken.objects.filter(user=self.user).exists())

    def test_fehler_beim_einreihen_liefert_weiter_204(self):
        with mock.patch(
            'backend.mail_utils.send_branded_mail_rate_limited', side_effect=RuntimeError('redis down'),
        ):
            r = self.post_json(URL, {'email': 'vergesslich@example.de'})
        self.assertEqual(r.status_code, 204)
