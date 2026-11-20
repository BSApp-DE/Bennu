import json
from unittest import mock

from django.test import SimpleTestCase, TestCase, override_settings

from benachrichtigungen.channels import telegram
from benachrichtigungen.channels.base import Notice, Recipient
from benachrichtigungen.channels.telegram_adapter import TelegramChannel, _public_url
from benachrichtigungen.models import TelegramAccount


@override_settings(TELEGRAM_BOT_TOKEN='tok')
class UrlButtonTests(TestCase):
    def send(self, notice):
        acc = TelegramAccount.objects.create(chat_id=5)
        with mock.patch.object(telegram, 'send_message') as m:
            TelegramChannel().send(Recipient('TELEGRAM', str(acc.pk)), notice)
        return m

    def test_url_becomes_button_not_text(self):
        m = self.send(Notice('Ergebnis', 'https://x.example/ligen/1?a=1'))
        self.assertEqual(m.call_args[0][1], 'Ergebnis')
        self.assertEqual(m.call_args[1]['url_button'], ('Zu den Details', 'https://x.example/ligen/1?a=1'))

    def test_messages_label(self):
        m = self.send(Notice('Neu', 'https://x.example/nachrichten'))
        self.assertEqual(m.call_args[1]['url_button'][0], 'Zu den Nachrichten')

    def test_localhost_uses_public_base(self):
        m = self.send(Notice('x', 'http://localhost:5173/ligen/1/match/2'))
        self.assertEqual(m.call_args[1]['url_button'][1], 'https://liga.bsapp.de/ligen/1/match/2')

    def test_no_url_no_button(self):
        self.assertIsNone(self.send(Notice('x')).call_args[1]['url_button'])

    def test_public_url_keeps_real_host(self):
        self.assertEqual(_public_url('https://liga.example.org/a'), 'https://liga.example.org/a')


class SendMessageUrlButtonTests(SimpleTestCase):
    @override_settings(TELEGRAM_BOT_TOKEN='tok')
    def test_request_contains_url_row(self):
        resp = mock.Mock(status=200, data=b'{"ok": true, "result": true}')
        with mock.patch.object(telegram._http, 'request', return_value=resp) as req:
            telegram.send_message(1, 'x', url_button=('Los', 'https://a.b/c'))
        kb = json.loads(req.call_args[1]['body'])['reply_markup']['inline_keyboard']
        self.assertEqual(kb, [[{'text': 'Los', 'url': 'https://a.b/c'}]])
