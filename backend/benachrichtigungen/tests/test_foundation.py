from django.db import IntegrityError, transaction
from django.test import override_settings

from benachrichtigungen.channels import base
from benachrichtigungen.channels.base import Channel, Notice, Recipient
from benachrichtigungen.dispatch import dispatch_event, emit_event
from benachrichtigungen.models import (
    ChannelPreference, DeliveryLog, EventType, NotificationEvent, PublicSubscription,
    TelegramAccount, TelegramLinkToken,
)
from tests_base import BaseAPITestCase


class FakeChannel(Channel):
    key = 'TELEGRAM'

    def __init__(self, refs=('a', 'b'), enabled=True):
        self.refs = refs
        self.enabled = enabled
        self.sent = []

    def is_enabled(self):
        return self.enabled

    def resolve_recipients(self, event):
        return [Recipient(self.key, r) for r in self.refs]

    def send(self, recipient, notice):
        self.sent.append((recipient, notice))


class ModelConstraintTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.liga = self.make_liga(region=self.region)
        self.verein = self.make_verein(region=self.region)
        self.account = TelegramAccount.objects.create(chat_id=111)

    def _create(self, **kw):
        with transaction.atomic():
            return PublicSubscription.objects.create(account=self.account, **kw)

    def test_subscription_requires_exactly_one_target(self):
        with self.assertRaises(IntegrityError):
            self._create()
        with self.assertRaises(IntegrityError):
            self._create(league=self.liga, club=self.verein)

    def test_subscription_unique_per_account_and_target(self):
        self._create(league=self.liga)
        with self.assertRaises(IntegrityError):
            self._create(league=self.liga)
        self._create(club=self.verein)
        with self.assertRaises(IntegrityError):
            self._create(club=self.verein)

    def test_chat_id_unique(self):
        with self.assertRaises(IntegrityError):
            TelegramAccount.objects.create(chat_id=111)

    def test_account_has_no_personal_data_fields(self):
        names = {f.name for f in TelegramAccount._meta.get_fields()}
        self.assertEqual(names, {'id', 'chat_id', 'user', 'created_at', 'blocked_at', 'subscriptions'})

    def test_user_delete_cascades_tokens_and_preferences(self):
        user = self.make_user('u1')
        TelegramLinkToken.objects.create(token_hash='h' * 64, user=user, expires_at='2030-01-01T00:00Z')
        ChannelPreference.objects.create(user=user, channel='TELEGRAM')
        user.delete()
        self.assertEqual(TelegramLinkToken.objects.count(), 0)
        self.assertEqual(ChannelPreference.objects.count(), 0)

    def test_channel_preference_default_and_unique(self):
        user = self.make_user('u2')
        pref = ChannelPreference.objects.create(user=user, channel='TELEGRAM')
        self.assertFalse(pref.internal_messages)
        with self.assertRaises(IntegrityError):
            ChannelPreference.objects.create(user=user, channel='TELEGRAM')


class DispatcherTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.channel = FakeChannel()
        base.register(self.channel)
        self.addCleanup(base.unregister, 'TELEGRAM')

    def test_emit_event_dedupes(self):
        e1, c1 = emit_event(dedupe_key='k1', type=EventType.MATCH_FINAL)
        e2, c2 = emit_event(dedupe_key='k1', type=EventType.MATCH_FINAL)
        self.assertTrue(c1)
        self.assertFalse(c2)
        self.assertEqual(e1.pk, e2.pk)
        self.assertEqual(NotificationEvent.objects.count(), 1)

    def test_dispatch_creates_pending_log_per_recipient(self):
        event, _ = emit_event(dedupe_key='k2', type=EventType.MATCHDAY_RESULT)
        logs = dispatch_event(event)
        self.assertEqual(len(logs), 2)
        self.assertTrue(all(log.status == DeliveryLog.Status.PENDING for log in logs))
        self.assertEqual(self.channel.sent, [])  # Fan-out sendet nichts

    def test_dispatch_is_idempotent(self):
        event, _ = emit_event(dedupe_key='k3', type=EventType.MATCHDAY_REMINDER)
        dispatch_event(event)
        self.assertEqual(dispatch_event(event), [])
        self.assertEqual(DeliveryLog.objects.count(), 2)

    def test_disabled_channel_is_skipped(self):
        self.channel.enabled = False
        event, _ = emit_event(dedupe_key='k4', type=EventType.MATCH_FINAL)
        self.assertEqual(dispatch_event(event), [])

    def test_registry_requires_key(self):
        class NoKey(FakeChannel):
            key = ''
        with self.assertRaises(ValueError):
            base.register(NoKey())

    def test_notice_is_plain_data(self):
        self.assertEqual(Notice(text='x').url, '')


class ConfigExposureTests(BaseAPITestCase):
    @override_settings(TELEGRAM_BOT_TOKEN='', TELEGRAM_BOT_USERNAME='bsapp_bot')
    def test_disabled_without_token(self):
        data = self.client.get('/api/config').json()
        self.assertIsNone(data['telegram_bot_username'])

    @override_settings(TELEGRAM_BOT_TOKEN='secret', TELEGRAM_BOT_USERNAME='bsapp_bot')
    def test_exposes_only_username(self):
        resp = self.client.get('/api/config')
        self.assertEqual(resp.json()['telegram_bot_username'], 'bsapp_bot')
        self.assertNotIn('secret', resp.content.decode())

    @override_settings(TELEGRAM_BOT_TOKEN='secret', TELEGRAM_BOT_USERNAME='')
    def test_enabled_without_username_is_null(self):
        self.assertIsNone(self.client.get('/api/config').json()['telegram_bot_username'])
