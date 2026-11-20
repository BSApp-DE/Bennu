"""Login-Code wahlweise per Telegram, mit E-Mail-Fallback (Issue #215)."""
from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.test import override_settings

from benachrichtigungen.channels import telegram as tg
from benachrichtigungen.models import TelegramAccount
from nachrichten.models import Benachrichtigungseinstellung
from tests_base import BaseAPITestCase

LOGIN_URL = '/api/auth/login'
VERIFY_URL = '/api/auth/mfa/verify'
RESEND_URL = '/api/auth/mfa/resend'
PROFILE_URL = '/api/auth/profile'
SEND = 'benachrichtigungen.channels.telegram.send_message'


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    TELEGRAM_BOT_TOKEN='123:abc',
)
class TelegramMfaTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.user = self.make_user('tgmfa', 'Testpass123!')
        TelegramAccount.objects.create(chat_id=4711, user=self.user)

    def _set_channel(self, channel='TELEGRAM', password='Testpass123!'):
        return self.patch_json(
            PROFILE_URL, {'mfa_channel': channel, 'current_password': password}, user=self.user
        )

    def _login(self):
        return self.post_json(LOGIN_URL, {'username': 'tgmfa', 'password': 'Testpass123!'})

    def test_channel_change_requires_password(self):
        self.assertEqual(self._set_channel(password='falsch').status_code, 400)
        r = self.patch_json(PROFILE_URL, {'mfa_channel': 'TELEGRAM'}, user=self.user)
        self.assertEqual(r.status_code, 400)

    def test_channel_telegram_requires_link(self):
        TelegramAccount.objects.all().delete()
        self.assertEqual(self._set_channel().status_code, 409)

    def test_invalid_channel(self):
        self.assertEqual(self._set_channel('SMS').status_code, 400)

    def test_channel_saved_and_returned(self):
        r = self._set_channel()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['mfa_channel'], 'TELEGRAM')

    def test_login_sends_code_via_telegram(self):
        self._set_channel()
        with mock.patch(SEND) as send:
            r = self._login()
        self.assertEqual(r.json()['method'], 'telegram')
        self.assertEqual(len(mail.outbox), 0)
        code = cache.get(f'mfa_mail:{self.user.id}')['code']
        self.assertIn(code, send.call_args.args[1])
        v = self.post_json(VERIFY_URL, {'mfa_token': r.json()['mfa_token'], 'code': code})
        self.assertEqual(v.status_code, 200)
        self.assertIn('access', v.json())

    def test_login_falls_back_to_mail_on_telegram_error(self):
        self._set_channel()
        with mock.patch(SEND, side_effect=tg.TelegramBlocked('x')):
            r = self._login()
        self.assertEqual(r.json()['method'], 'mail')
        self.assertEqual(len(mail.outbox), 1)

    def test_resend_with_mail_channel_is_fallback(self):
        self._set_channel()
        with mock.patch(SEND):
            token = self._login().json()['mfa_token']
        r = self.post_json(RESEND_URL, {'mfa_token': token, 'channel': 'MAIL'})
        self.assertEqual(r.status_code, 204)
        self.assertEqual(len(mail.outbox), 1)
        code = cache.get(f'mfa_mail:{self.user.id}')['code']
        v = self.post_json(VERIFY_URL, {'mfa_token': token, 'code': code})
        self.assertEqual(v.status_code, 200)

    def test_resend_without_channel_stays_telegram(self):
        self._set_channel()
        with mock.patch(SEND) as send:
            token = self._login().json()['mfa_token']
            self.post_json(RESEND_URL, {'mfa_token': token})
        self.assertEqual(send.call_count, 2)
        self.assertEqual(len(mail.outbox), 0)

    def test_default_is_mail(self):
        r = self._login()
        self.assertEqual(r.json()['method'], 'mail')

    def test_unlink_resets_mfa_channel(self):
        self._set_channel()
        r = self.delete('/api/benachrichtigungen/telegram', user=self.user)
        self.assertEqual(r.status_code, 204)
        self.assertEqual(Benachrichtigungseinstellung.objects.get(user=self.user).mfa_kanal, 'MAIL')
        self.assertEqual(self._login().json()['method'], 'mail')

    def test_wrong_telegram_code_rejected(self):
        self._set_channel()
        with mock.patch(SEND):
            token = self._login().json()['mfa_token']
        v = self.post_json(VERIFY_URL, {'mfa_token': token, 'code': '000000'})
        self.assertEqual(v.status_code, 401)
