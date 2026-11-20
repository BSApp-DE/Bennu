import json
from unittest import mock

from django.test import SimpleTestCase, override_settings

from benachrichtigungen.channels import telegram
from benachrichtigungen.channels.base import Notice, Recipient
from benachrichtigungen.channels.telegram_adapter import TelegramChannel
from benachrichtigungen.models import TelegramAccount
from django.test import TestCase


@override_settings(TELEGRAM_BOT_TOKEN='tok')
class HtmlLinkTests(TestCase):
    def send(self, notice):
        acc = TelegramAccount.objects.create(chat_id=5)
        with mock.patch.object(telegram, 'send_message') as m:
            TelegramChannel().send(Recipient('TELEGRAM', str(acc.pk)), notice)
        return m

    def test_link_is_clickable_short_label_and_text_escaped(self):
        m = self.send(Notice('A <b> & B', 'https://x.example/ligen/1?a=1&b=2'))
        text = m.call_args[0][1]
        self.assertIn('A &lt;b&gt; &amp; B', text)
        self.assertIn('<a href="https://x.example/ligen/1?a=1&amp;b=2">Zu den Details</a>', text)
        self.assertTrue(m.call_args[1]['html'])

    def test_messages_link_label(self):
        m = self.send(Notice('Neu', 'https://x.example/nachrichten'))
        self.assertIn('>Zu den Nachrichten</a>', m.call_args[0][1])


class SendMessageParseModeTests(SimpleTestCase):
    @override_settings(TELEGRAM_BOT_TOKEN='tok')
    def test_parse_mode_html_only_when_requested(self):
        resp = mock.Mock(status=200, data=b'{"ok": true, "result": true}')
        with mock.patch.object(telegram._http, 'request', return_value=resp) as req:
            telegram.send_message(1, 'x')
            self.assertNotIn('parse_mode', json.loads(req.call_args[1]['body']))
            telegram.send_message(1, 'x', html=True)
            self.assertEqual(json.loads(req.call_args[1]['body'])['parse_mode'], 'HTML')
