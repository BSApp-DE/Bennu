"""Verknüpfen eines Telegram-Chats verlangt das aktuelle Passwort (Security-Review #216)."""
from django.core.cache import cache
from django.test import override_settings

from benachrichtigungen.models import TelegramLinkToken
from tests_base import BaseAPITestCase

URL = '/api/benachrichtigungen/telegram/link-token'


@override_settings(TELEGRAM_BOT_TOKEN='tok', TELEGRAM_BOT_USERNAME='liga_bot')
class LinkTokenPasswordTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.user = self.make_user('anna', password='Richtig-123!', email='anna@test.de')

    def post(self, body):
        return self.post_json(URL, body, user=self.user)

    def test_correct_password_creates_token(self):
        r = self.post({'current_password': 'Richtig-123!'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(TelegramLinkToken.objects.filter(user=self.user).count(), 1)

    def test_wrong_password_is_forbidden_and_creates_no_token(self):
        r = self.post({'current_password': 'falsch'})
        self.assertEqual(r.status_code, 403)
        self.assertFalse(TelegramLinkToken.objects.exists())

    def test_missing_password_is_rejected(self):
        self.assertEqual(self.post({}).status_code, 422)

    def test_wrong_attempts_count_against_rate_limit(self):
        for _ in range(5):
            self.assertEqual(self.post({'current_password': 'falsch'}).status_code, 403)
        self.assertEqual(self.post({'current_password': 'Richtig-123!'}).status_code, 429)
