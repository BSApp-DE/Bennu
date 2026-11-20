import json
import logging
from unittest import mock

import urllib3
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from benachrichtigungen import bot
from benachrichtigungen.channels import telegram
from benachrichtigungen.models import PublicSubscription, TelegramAccount
from tests_base import BaseAPITestCase

SECRET = 'geheim-geheim'
TOKEN = '123456:SUPER-SECRET-TOKEN'
URL = '/api/telegram/webhook'


def msg(chat_id, text, chat_type='private'):
    return {'update_id': 1, 'message': {'chat': {'id': chat_id, 'type': chat_type}, 'text': text,
                                         'from': {'first_name': 'Max', 'username': 'max'}}}


def cb(chat_id, data):
    return {'update_id': 2, 'callback_query': {'id': 'cbid', 'data': data,
                                                'message': {'chat': {'id': chat_id, 'type': 'private'}}}}


@override_settings(TELEGRAM_BOT_TOKEN=TOKEN, TELEGRAM_WEBHOOK_SECRET=SECRET)
class BotBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.region = self.make_region()
        self.liga = self.make_liga(name='Kreisliga', region=self.region)
        self.verein = self.make_verein(name='SV Test', region=self.region)
        p = mock.patch.object(telegram, 'send_message')
        self.send = p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(telegram, 'answer_callback_query')
        self.answer = p.start()
        self.addCleanup(p.stop)

    def post(self, payload, secret=SECRET):
        headers = {'HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN': secret} if secret is not None else {}
        return self.client.post(URL, data=json.dumps(payload), content_type='application/json', **headers)

    def last_text(self):
        return self.send.call_args[0][1]

    def last_buttons(self):
        args = self.send.call_args[0]
        return args[2] if len(args) > 2 else None


class WebhookAuthTests(BotBase):
    def test_missing_secret_403(self):
        self.assertEqual(self.post(msg(1, '/hilfe'), secret=None).status_code, 403)
        self.send.assert_not_called()

    def test_wrong_secret_403(self):
        self.assertEqual(self.post(msg(1, '/hilfe'), secret='falsch').status_code, 403)
        self.assertEqual(TelegramAccount.objects.count(), 0)

    @override_settings(TELEGRAM_WEBHOOK_SECRET='')
    def test_empty_configured_secret_never_accepted(self):
        self.assertEqual(self.post(msg(1, '/hilfe'), secret='').status_code, 403)

    @override_settings(TELEGRAM_BOT_TOKEN='')
    def test_disabled_without_token_404(self):
        self.assertEqual(self.post(msg(1, '/hilfe')).status_code, 404)

    def test_invalid_body_still_200(self):
        resp = self.client.post(URL, data='kein json', content_type='application/json',
                                HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=SECRET)
        self.assertEqual(resp.status_code, 200)

    def test_unknown_update_type_ignored(self):
        resp = self.post({'update_id': 5, 'edited_message': {'chat': {'id': 1}}})
        self.assertEqual(resp.status_code, 200)
        self.send.assert_not_called()

    def test_processing_error_still_200(self):
        self.send.side_effect = RuntimeError('boom')
        self.assertEqual(self.post(msg(1, '/hilfe')).status_code, 200)

    def test_group_chats_ignored(self):
        self.post(msg(-100, '/start liga_1', chat_type='group'))
        self.send.assert_not_called()
        self.assertEqual(TelegramAccount.objects.count(), 0)


class SubscribeTests(BotBase):
    def test_start_asks_for_confirmation_without_subscribing(self):
        self.post(msg(7, f'/start liga_{self.liga.pk}'))
        self.assertIn('Kreisliga', self.last_text())
        self.assertEqual([b[1] for b in self.last_buttons()[0]], [f'sub:liga:{self.liga.pk}', 'cancel'])
        self.assertEqual(PublicSubscription.objects.count(), 0)
        self.assertEqual(TelegramAccount.objects.get().chat_id, 7)

    def test_confirm_creates_subscription_for_league_and_club(self):
        self.post(cb(7, f'sub:liga:{self.liga.pk}'))
        self.post(cb(7, f'sub:verein:{self.verein.pk}'))
        subs = PublicSubscription.objects.order_by('id')
        self.assertEqual(subs.count(), 2)
        self.assertEqual(subs[0].league_id, self.liga.pk)
        self.assertEqual(subs[1].club_id, self.verein.pk)
        self.assertTrue(all(s.confirmed_at for s in subs))
        self.answer.assert_called()

    def test_duplicate_confirm_is_idempotent(self):
        self.post(cb(7, f'sub:liga:{self.liga.pk}'))
        self.post(cb(7, f'sub:liga:{self.liga.pk}'))
        self.assertEqual(PublicSubscription.objects.count(), 1)
        self.assertIn('schon', self.last_text())

    def test_cancel_creates_nothing(self):
        self.post(cb(7, 'cancel'))
        self.assertEqual(PublicSubscription.objects.count(), 0)

    def test_invalid_or_unknown_payload(self):
        for payload in ('liga_99999', 'verein_99999', 'foo', 'liga_abc'):
            self.post(msg(7, f'/start {payload}'))
            self.assertIn('kenne ich leider nicht', self.last_text(), payload)
        self.post(cb(7, 'sub:liga:99999'))
        self.assertEqual(PublicSubscription.objects.count(), 0)

    def test_only_chat_id_is_stored(self):
        self.post(msg(7, '/start'))
        account = TelegramAccount.objects.get()
        self.assertEqual(account.chat_id, 7)
        self.assertIsNone(account.user_id)

    def test_help_and_privacy(self):
        self.post(msg(7, '/hilfe'))
        self.assertIn('/abos', self.last_text())
        self.post(msg(7, '/datenschutz'))
        self.assertIn('Telefonnummer', self.last_text())
        self.post(msg(7, '/start@liga_bot'))
        self.assertIn('Willkommen', self.last_text())


class ManageTests(BotBase):
    def setUp(self):
        super().setUp()
        self.post(cb(7, f'sub:liga:{self.liga.pk}'))
        self.post(cb(7, f'sub:verein:{self.verein.pk}'))

    def test_list_shows_subscriptions_with_remove_buttons(self):
        self.post(msg(7, '/abos'))
        self.assertIn('Liga Kreisliga', self.last_text())
        self.assertIn('Verein SV Test', self.last_text())
        data = [b[1] for row in self.last_buttons() for b in row]
        self.assertIn('unsub_all', data)
        self.assertEqual(len([d for d in data if d.startswith('unsub:')]), 2)

    def test_list_empty(self):
        self.post(msg(8, '/abos'))
        self.assertIn('keine Abos', self.last_text())

    def test_remove_one(self):
        sub = PublicSubscription.objects.get(league=self.liga)
        self.post(cb(7, f'unsub:{sub.pk}'))
        self.assertEqual(PublicSubscription.objects.count(), 1)

    def test_remove_foreign_subscription_not_possible(self):
        sub = PublicSubscription.objects.get(league=self.liga)
        self.post(cb(8, f'unsub:{sub.pk}'))
        self.assertEqual(PublicSubscription.objects.count(), 2)
        self.assertIn('gibt es nicht', self.last_text())

    def test_stop_lists_and_stop_all_removes_everything(self):
        self.post(msg(7, '/stop'))
        self.assertIn('Welches Abo', self.last_text())
        self.post(msg(7, '/stop_alle'))
        self.assertEqual(PublicSubscription.objects.count(), 0)
        self.assertIn('2 Abo(s) beendet', self.last_text())

    def test_unsub_all_button(self):
        self.post(cb(7, 'unsub_all'))
        self.assertEqual(PublicSubscription.objects.count(), 0)

    def test_stop_all_only_affects_own_account(self):
        self.post(cb(8, f'sub:liga:{self.liga.pk}'))
        self.post(msg(7, '/stop_alle'))
        self.assertEqual(PublicSubscription.objects.get().account.chat_id, 8)


class BlockedTests(BotBase):
    def test_403_on_send_marks_account_blocked_and_start_reactivates(self):
        self.send.side_effect = telegram.TelegramBlocked('sendMessage: HTTP 403')
        self.post(msg(7, '/hilfe'))
        self.assertIsNotNone(TelegramAccount.objects.get().blocked_at)
        self.send.side_effect = None
        self.post(msg(7, '/start'))
        self.assertIsNone(TelegramAccount.objects.get().blocked_at)

    def test_my_chat_member_kicked_marks_blocked(self):
        TelegramAccount.objects.create(chat_id=7)
        self.post({'update_id': 3, 'my_chat_member': {
            'chat': {'id': 7, 'type': 'private'}, 'new_chat_member': {'status': 'kicked'}}})
        self.assertIsNotNone(TelegramAccount.objects.get().blocked_at)

    def test_my_chat_member_unknown_chat_creates_nothing(self):
        self.post({'update_id': 3, 'my_chat_member': {
            'chat': {'id': 9, 'type': 'private'}, 'new_chat_member': {'status': 'kicked'}}})
        self.assertEqual(TelegramAccount.objects.count(), 0)


class RateLimitTests(BotBase):
    def test_excess_updates_are_ignored(self):
        for _ in range(bot.RATE_LIMIT + 5):
            self.post(msg(7, '/hilfe'))
        self.assertEqual(self.send.call_count, bot.RATE_LIMIT)
        self.post(msg(8, '/hilfe'))  # anderer Chat ist nicht betroffen
        self.assertEqual(self.send.call_count, bot.RATE_LIMIT + 1)


@override_settings(TELEGRAM_BOT_TOKEN=TOKEN, TELEGRAM_WEBHOOK_SECRET=SECRET)
class ClientTests(BaseAPITestCase):
    def _resp(self, status, body=b'{"ok": true}'):
        return mock.Mock(status=status, data=body)

    def test_send_message_builds_request(self):
        with mock.patch.object(telegram._http, 'request', return_value=self._resp(200)) as req:
            telegram.send_message(5, 'Hallo', [[('Ja', 'a'), ('Nein', 'b')]])
        args, kwargs = req.call_args
        self.assertEqual(args[1], f'https://api.telegram.org/bot{TOKEN}/sendMessage')
        body = json.loads(kwargs['body'])
        self.assertEqual(body['chat_id'], 5)
        self.assertEqual(body['reply_markup']['inline_keyboard'][0][1],
                         {'text': 'Nein', 'callback_data': 'b'})

    def test_403_raises_blocked(self):
        with mock.patch.object(telegram._http, 'request', return_value=self._resp(403)):
            with self.assertRaises(telegram.TelegramBlocked):
                telegram.send_message(5, 'x')

    def test_token_never_in_errors_or_logs(self):
        err = urllib3.exceptions.MaxRetryError(None, f'/bot{TOKEN}/sendMessage')
        with mock.patch.object(telegram._http, 'request', side_effect=err):
            with self.assertRaises(telegram.TelegramError) as ctx:
                telegram.send_message(5, 'x')
        self.assertNotIn(TOKEN, str(ctx.exception))
        self.assertIsNone(ctx.exception.__cause__)
        self.assertTrue(ctx.exception.__suppress_context__)

        # Bot-Logik loggt den Fehler ohne Token
        account = TelegramAccount.objects.create(chat_id=5)
        with mock.patch.object(telegram._http, 'request', side_effect=err):
            with self.assertLogs('benachrichtigungen', level=logging.WARNING) as logs:
                bot._send(account, 'x')
        self.assertNotIn(TOKEN, '\n'.join(logs.output))

    def test_http_error_status(self):
        with mock.patch.object(telegram._http, 'request', return_value=self._resp(500)):
            with self.assertRaises(telegram.TelegramError):
                telegram.answer_callback_query('1')

    @override_settings(TELEGRAM_BOT_TOKEN='')
    def test_disabled_raises(self):
        with self.assertRaises(telegram.TelegramError):
            telegram.send_message(5, 'x')


@override_settings(TELEGRAM_BOT_TOKEN=TOKEN, TELEGRAM_WEBHOOK_SECRET=SECRET,
                   FRONTEND_URL='https://liga.example.org/')
class SetWebhookCommandTests(BaseAPITestCase):
    def test_sets_webhook_with_default_url(self):
        with mock.patch.object(telegram, 'set_webhook') as sw:
            call_command('telegram_set_webhook', stdout=mock.Mock())
        sw.assert_called_once_with('https://liga.example.org/api/telegram/webhook', SECRET)

    def test_rejects_http_url(self):
        with self.assertRaises(CommandError):
            call_command('telegram_set_webhook', url='http://x.de/hook')

    @override_settings(TELEGRAM_WEBHOOK_SECRET='')
    def test_requires_secret(self):
        with self.assertRaises(CommandError):
            call_command('telegram_set_webhook')

    @override_settings(TELEGRAM_BOT_TOKEN='')
    def test_requires_token(self):
        with self.assertRaises(CommandError):
            call_command('telegram_set_webhook')


@override_settings(TELEGRAM_BOT_TOKEN=TOKEN, DEBUG=True)
class PollCommandTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        p = mock.patch.object(telegram, 'delete_webhook')
        self.delete_webhook = p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(telegram, 'send_message')
        self.send = p.start()
        self.addCleanup(p.stop)

    def test_refuses_without_debug(self):
        with override_settings(DEBUG=False):
            with self.assertRaises(CommandError):
                call_command('telegram_poll', once=True)
        self.delete_webhook.assert_not_called()

    @override_settings(TELEGRAM_BOT_TOKEN='')
    def test_requires_token(self):
        with self.assertRaises(CommandError):
            call_command('telegram_poll', once=True)

    def test_once_deletes_webhook_and_processes_updates(self):
        updates = [msg(5, '/hilfe') | {'update_id': 10}, {'update_id': 11, 'garbage': True}]
        with mock.patch.object(telegram, 'get_updates', return_value=updates) as get:
            call_command('telegram_poll', once=True, stdout=mock.Mock())
        self.delete_webhook.assert_called_once()
        get.assert_called_once_with(None, poll_seconds=0)
        self.assertEqual(TelegramAccount.objects.get().chat_id, 5)
        self.send.assert_called_once()

    def test_offset_advances_past_last_update(self):
        batches = [[msg(5, '/hilfe') | {'update_id': 10}], KeyboardInterrupt()]
        with mock.patch.object(telegram, 'get_updates', side_effect=batches) as get:
            call_command('telegram_poll', stdout=mock.Mock())
        self.assertEqual(get.call_args_list[1].args[0], 11)

    def test_processing_error_does_not_stop_polling(self):
        self.send.side_effect = RuntimeError('boom')
        with mock.patch.object(telegram, 'get_updates', return_value=[msg(5, '/hilfe')]):
            with self.assertLogs('benachrichtigungen', level='ERROR'):
                call_command('telegram_poll', once=True, stdout=mock.Mock())

    def test_client_get_updates_builds_request(self):
        resp = mock.Mock(status=200, data=b'{"ok": true, "result": [{"update_id": 1}]}')
        with override_settings(TELEGRAM_BOT_TOKEN=TOKEN), \
                mock.patch.object(telegram._http, 'request', return_value=resp) as req:
            self.assertEqual(telegram.get_updates(7), [{'update_id': 1}])
        body = json.loads(req.call_args.kwargs['body'])
        self.assertEqual((body['offset'], body['timeout']), (7, 25))
        self.assertTrue(req.call_args[0][1].endswith('/getUpdates'))
