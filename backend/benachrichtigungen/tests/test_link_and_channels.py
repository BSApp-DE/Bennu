"""Konto-Verknüpfung, Kanalwahl und Zustellung interner Nachrichten (Issue #213)."""
import datetime
from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone

from benachrichtigungen import delivery, tasks
from benachrichtigungen.channels import base, telegram
from benachrichtigungen.channels.telegram_adapter import TelegramChannel
from benachrichtigungen.link_tokens import hash_link_token
from benachrichtigungen.models import (
    DeliveryLog, EventType, NotificationEvent, PublicSubscription, TelegramAccount, TelegramLinkToken,
)
from nachrichten.models import Benachrichtigungseinstellung, Nachricht
from nachrichten.tasks import _send_digest_fuer_intervall, _send_immediate_notification
from tests_base import BaseAPITestCase
from wettkampf.models import Liga

LINK = '/api/benachrichtigungen/telegram'
WEBHOOK = '/api/telegram/webhook'
SECRET = 'geheim-geheim'
Intervall = Benachrichtigungseinstellung.Intervall
PW_BODY = '{"current_password": "Testpass123!"}'  # Standard-Passwort aus make_user


@override_settings(TELEGRAM_BOT_TOKEN='tok', TELEGRAM_BOT_USERNAME='liga_bot',
                   TELEGRAM_WEBHOOK_SECRET=SECRET, HUEY={'immediate': True},
                   EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class Base(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        base.register(TelegramChannel())
        self.user = self.make_user('anna', email='anna@test.de')
        self.sender = self.make_user('bob', email='bob@test.de')
        p = mock.patch.object(telegram, 'send_message')
        self.send = p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(telegram, 'answer_callback_query')
        p.start()
        self.addCleanup(p.stop)

    def get_json(self, url, user=None):
        return self.client.get(url, **(self.auth(user) if user else {}))

    def token_for(self, user):
        r = self.client.post(f'{LINK}/link-token', PW_BODY, content_type='application/json', **self.auth(user))
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()['token']

    def start(self, chat_id, text, chat_type='private'):
        import json
        body = {'update_id': 1, 'message': {'chat': {'id': chat_id, 'type': chat_type}, 'text': text}}
        return self.client.post(WEBHOOK, data=json.dumps(body), content_type='application/json',
                                HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=SECRET)

    def link(self, user, chat_id=77):
        self.start(chat_id, f'/start link_{self.token_for(user)}')
        return TelegramAccount.objects.get(chat_id=chat_id)

    def last_text(self):
        return self.send.call_args[0][1]


class LinkTokenEndpointTests(Base):
    def test_unauthenticated_401(self):
        self.assertEqual(self.client.post(f'{LINK}/link-token').status_code, 401)
        self.assertEqual(self.client.get(LINK).status_code, 401)
        self.assertEqual(self.client.delete(LINK).status_code, 401)

    def test_token_response_hash_only_and_ttl(self):
        r = self.client.post(f'{LINK}/link-token', PW_BODY, content_type='application/json', **self.auth(self.user))
        data = r.json()
        self.assertEqual(data['deep_link'], f"https://t.me/liga_bot?start=link_{data['token']}")
        stored = TelegramLinkToken.objects.get()
        self.assertEqual(stored.token_hash, hash_link_token(data['token']))
        self.assertNotIn(data['token'], stored.token_hash)
        self.assertEqual(stored.user, self.user)
        delta = stored.expires_at - timezone.now()
        self.assertTrue(datetime.timedelta(minutes=9) < delta <= datetime.timedelta(minutes=10))

    def test_new_token_invalidates_previous_unused(self):
        first = self.token_for(self.user)
        second = self.token_for(self.user)
        self.assertEqual(TelegramLinkToken.objects.count(), 1)
        self.start(5, f'/start link_{first}')
        self.assertIn('abgelaufen oder ungültig', self.last_text())
        self.start(5, f'/start link_{second}')
        self.assertIn('Fertig', self.last_text())

    def test_rate_limited(self):
        for _ in range(5):
            self.assertEqual(self.client.post(f'{LINK}/link-token', PW_BODY, content_type='application/json', **self.auth(self.user)).status_code, 200)
        self.assertEqual(self.client.post(f'{LINK}/link-token', PW_BODY, content_type='application/json', **self.auth(self.user)).status_code, 429)
        # anderer User nicht betroffen
        self.assertEqual(self.client.post(f'{LINK}/link-token', PW_BODY, content_type='application/json', **self.auth(self.sender)).status_code, 200)

    @override_settings(TELEGRAM_BOT_TOKEN='')
    def test_404_when_telegram_disabled(self):
        self.assertEqual(self.client.post(f'{LINK}/link-token', PW_BODY, content_type='application/json', **self.auth(self.user)).status_code, 404)


class BotLinkTests(Base):
    def test_link_binds_chat_and_confirms(self):
        account = self.link(self.user)
        self.assertEqual(account.user, self.user)
        self.assertIn('verknüpft', self.last_text())
        self.assertNotIn('anna', self.last_text())  # kein Klarname/Username im Chat

    def test_token_single_use(self):
        token = self.token_for(self.user)
        self.start(1, f'/start link_{token}')
        self.start(2, f'/start link_{token}')
        self.assertIn('abgelaufen oder ungültig', self.last_text())
        self.assertIsNone(TelegramAccount.objects.get(chat_id=2).user)
        self.assertIsNotNone(TelegramLinkToken.objects.get().used_at)

    def test_expired_token_rejected(self):
        token = self.token_for(self.user)
        TelegramLinkToken.objects.update(expires_at=timezone.now() - datetime.timedelta(seconds=1))
        self.start(1, f'/start link_{token}')
        self.assertIn('abgelaufen oder ungültig', self.last_text())
        self.assertIsNone(TelegramAccount.objects.get(chat_id=1).user)

    def test_unknown_and_malformed_tokens_rejected(self):
        for payload in ('link_' + 'a' * 32, 'link_kurz', 'link_', 'link_' + 'ä' * 30):
            self.start(1, f'/start {payload}')
            self.assertIn('abgelaufen oder ungültig', self.last_text(), payload)
        self.assertIsNone(TelegramAccount.objects.get(chat_id=1).user)

    def test_chat_linked_to_other_user_is_rejected_explicitly(self):
        self.link(self.user, chat_id=9)
        token = self.token_for(self.sender)
        self.start(9, f'/start link_{token}')
        self.assertIn('bereits mit einem anderen Konto', self.last_text())
        self.assertEqual(TelegramAccount.objects.get(chat_id=9).user, self.user)
        self.assertIsNone(TelegramLinkToken.objects.get(user=self.sender).used_at)

    def test_same_user_relink_is_idempotent(self):
        self.link(self.user, chat_id=9)
        self.link(self.user, chat_id=9)
        self.assertEqual(TelegramAccount.objects.filter(chat_id=9, user=self.user).count(), 1)

    def test_link_keeps_existing_public_subscriptions(self):
        liga = self.make_liga(modus=Liga.Modus.SATZSYSTEM)
        acc = TelegramAccount.objects.create(chat_id=9)
        PublicSubscription.objects.create(account=acc, league=liga, event_types=[EventType.MATCH_FINAL],
                                          confirmed_at=timezone.now())
        self.link(self.user, chat_id=9)
        self.assertEqual(PublicSubscription.objects.filter(account__user=self.user).count(), 1)


class StatusAndUnlinkTests(Base):
    def test_status_only_own(self):
        self.link(self.user)
        self.assertTrue(self.get_json(LINK, self.user).json()['linked'])
        self.assertFalse(self.get_json(LINK, self.sender).json()['linked'])

    def test_unlink_deletes_account_without_subscriptions(self):
        self.link(self.user)
        Benachrichtigungseinstellung.objects.create(user=self.user, kanal_mail=False, kanal_telegram=True)
        self.assertEqual(self.client.delete(LINK, **self.auth(self.user)).status_code, 204)
        self.assertEqual(TelegramAccount.objects.count(), 0)
        e = Benachrichtigungseinstellung.objects.get(user=self.user)
        self.assertEqual((e.kanal_mail, e.kanal_telegram), (True, False))

    def test_unlink_keeps_account_with_public_subscriptions_but_detaches_user(self):
        account = self.link(self.user)
        PublicSubscription.objects.create(account=account, league=self.make_liga(),
                                          event_types=[EventType.MATCH_FINAL], confirmed_at=timezone.now())
        self.client.delete(LINK, **self.auth(self.user))
        account.refresh_from_db()
        self.assertIsNone(account.user)
        self.assertEqual(account.subscriptions.count(), 1)

    def test_unlink_does_not_touch_other_users_accounts(self):
        self.link(self.sender, chat_id=5)
        self.link(self.user, chat_id=6)
        self.client.delete(LINK, **self.auth(self.user))
        self.assertTrue(TelegramAccount.objects.filter(chat_id=5, user=self.sender).exists())
        self.assertFalse(TelegramAccount.objects.filter(chat_id=6).exists())

    def test_unused_tokens_removed_on_unlink(self):
        self.token_for(self.user)
        self.client.delete(LINK, **self.auth(self.user))
        self.assertEqual(TelegramLinkToken.objects.count(), 0)

    def test_deleting_user_removes_telegram_data(self):
        self.link(self.user)
        self.token_for(self.user)
        Benachrichtigungseinstellung.objects.create(user=self.user, kanal_telegram=True)
        admin = self.make_staff()
        self.assertEqual(self.client.delete(f'/api/users/{self.user.pk}', **self.auth(admin)).status_code, 204)
        self.assertEqual(TelegramAccount.objects.count(), 0)
        self.assertEqual(TelegramLinkToken.objects.count(), 0)


class ProfileChannelTests(Base):
    def patch(self, channels, user=None):
        return self.patch_json('/api/auth/profile', {'notification_channels': channels}, user or self.user)

    def test_default_is_mail_only(self):
        self.assertEqual(self.get_json('/api/auth/me', self.user).json()['notification_channels'], ['MAIL'])

    def test_telegram_requires_link(self):
        self.assertEqual(self.patch(['TELEGRAM']).status_code, 409)
        self.assertEqual(self.patch(['MAIL', 'TELEGRAM']).status_code, 409)

    def test_choose_channels_when_linked(self):
        self.link(self.user)
        self.assertEqual(self.patch(['TELEGRAM']).json()['notification_channels'], ['TELEGRAM'])
        self.assertEqual(self.patch(['MAIL', 'TELEGRAM']).json()['notification_channels'], ['MAIL', 'TELEGRAM'])
        self.assertEqual(self.patch(['MAIL']).json()['notification_channels'], ['MAIL'])

    def test_invalid_channels_rejected(self):
        self.assertEqual(self.patch([]).status_code, 400)
        self.assertEqual(self.patch(['SMS']).status_code, 400)

    def test_interval_and_channels_are_independent(self):
        self.link(self.user)
        self.patch_json('/api/auth/profile', {'notification_interval': 'SOFORT',
                                              'notification_channels': ['TELEGRAM']}, self.user)
        e = Benachrichtigungseinstellung.objects.get(user=self.user)
        self.assertEqual((e.intervall, e.kanal_telegram, e.kanal_mail), ('SOFORT', True, False))
        self.patch(['MAIL'])
        e.refresh_from_db()
        self.assertEqual(e.intervall, 'SOFORT')

    def test_only_own_settings_changed(self):
        self.link(self.user)
        self.patch(['TELEGRAM'])
        self.assertFalse(Benachrichtigungseinstellung.objects.filter(user=self.sender, kanal_telegram=True).exists())


class ImmediateDeliveryTests(Base):
    def setUp(self):
        super().setUp()
        self.account = self.link(self.user)
        self.send.reset_mock()

    def settings(self, **kw):
        kw.setdefault('intervall', Intervall.SOFORT)
        return Benachrichtigungseinstellung.objects.update_or_create(user=self.user, defaults=kw)[0]

    def message(self):
        return Nachricht.objects.create(sender=self.sender, empfaenger=self.user,
                                        betreff='Geheimer Betreff', text='Vertraulicher Inhalt')

    def test_telegram_only_sends_generic_hint_without_mail(self):
        self.settings(kanal_mail=False, kanal_telegram=True)
        _send_immediate_notification(self.message().id)
        self.assertEqual(len(mail.outbox), 0)
        chat_id, text = self.send.call_args[0]
        self.assertEqual(chat_id, 77)
        self.assertIn('neue Nachricht', text)
        self.assertIn('/nachrichten', self.send.call_args[1]['url_button'][1])
        for secret in ('Geheimer Betreff', 'Vertraulicher Inhalt', 'bob', 'anna'):
            self.assertNotIn(secret, text)

    def test_both_channels(self):
        self.settings(kanal_mail=True, kanal_telegram=True)
        _send_immediate_notification(self.message().id)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.send.call_count, 1)

    def test_default_mail_only_unchanged(self):
        self.settings()
        _send_immediate_notification(self.message().id)
        self.assertEqual(len(mail.outbox), 1)
        self.send.assert_not_called()

    def test_interval_is_respected_for_telegram(self):
        self.settings(intervall=Intervall.TAEGLICH, kanal_mail=False, kanal_telegram=True)
        _send_immediate_notification(self.message().id)
        self.send.assert_not_called()

    def test_telegram_chosen_but_blocked_falls_back_to_mail(self):
        self.settings(kanal_mail=False, kanal_telegram=True)
        TelegramAccount.objects.update(blocked_at=timezone.now())
        _send_immediate_notification(self.message().id)
        self.assertEqual(len(mail.outbox), 1)
        self.send.assert_not_called()

    @override_settings(TELEGRAM_BOT_TOKEN='')
    def test_telegram_disabled_falls_back_to_mail(self):
        self.settings(kanal_mail=False, kanal_telegram=True)
        _send_immediate_notification(self.message().id)
        self.assertEqual(len(mail.outbox), 1)

    def test_telegram_works_without_email_address(self):
        self.user.email = ''
        self.user.save()
        self.settings(kanal_mail=False, kanal_telegram=True)
        _send_immediate_notification(self.message().id)
        self.assertEqual(self.send.call_count, 1)
        self.assertEqual(len(mail.outbox), 0)

    def test_telegram_failure_never_breaks_mail(self):
        self.settings(kanal_mail=True, kanal_telegram=True)
        with mock.patch.object(delivery, 'emit_event', side_effect=RuntimeError('boom')), \
                self.assertLogs('benachrichtigungen', level='ERROR'):
            _send_immediate_notification(self.message().id)
        self.assertEqual(len(mail.outbox), 1)

    def test_same_message_not_sent_twice(self):
        self.settings(kanal_mail=False, kanal_telegram=True)
        n = self.message()
        _send_immediate_notification(n.id)
        _send_immediate_notification(n.id)
        self.assertEqual(self.send.call_count, 1)
        self.assertEqual(NotificationEvent.objects.filter(type=EventType.INTERNAL_MESSAGE).count(), 1)

    def test_blocked_at_send_time_marks_account(self):
        self.settings(kanal_mail=False, kanal_telegram=True)
        self.send.side_effect = telegram.TelegramBlocked('x')
        _send_immediate_notification(self.message().id)
        self.assertIsNotNone(TelegramAccount.objects.get().blocked_at)
        self.assertEqual(DeliveryLog.objects.get().error_code, 'blocked')


class DigestDeliveryTests(Base):
    def setUp(self):
        super().setUp()
        self.link(self.user)
        self.send.reset_mock()
        for i in range(3):
            Nachricht.objects.create(sender=self.sender, empfaenger=self.user, betreff=f'Streng geheim {i}', text='x')

    def settings(self, **kw):
        return Benachrichtigungseinstellung.objects.update_or_create(
            user=self.user, defaults={'intervall': Intervall.TAEGLICH, **kw})[0]

    def test_telegram_digest_has_count_and_no_content(self):
        self.settings(kanal_mail=False, kanal_telegram=True)
        self.assertEqual(_send_digest_fuer_intervall(Intervall.TAEGLICH), 1)
        self.assertEqual(len(mail.outbox), 0)
        text = self.send.call_args[0][1]
        self.assertIn('3 ungelesene Nachrichten', text)
        self.assertNotIn('Streng geheim', text)

    def test_both_channels_digest(self):
        self.settings(kanal_mail=True, kanal_telegram=True)
        _send_digest_fuer_intervall(Intervall.TAEGLICH)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.send.call_count, 1)

    def test_only_new_messages_setting_applies_to_telegram(self):
        e = self.settings(kanal_mail=False, kanal_telegram=True, nur_neue_nachrichten=True,
                          letzte_benachrichtigung_am=timezone.now() + datetime.timedelta(minutes=1))
        _send_digest_fuer_intervall(Intervall.TAEGLICH)
        self.send.assert_not_called()  # nichts Neues seit der letzten Benachrichtigung
        self.assertIsNotNone(e.pk)

    def test_digest_resent_for_still_unread_messages(self):
        self.settings(kanal_mail=False, kanal_telegram=True)
        _send_digest_fuer_intervall(Intervall.TAEGLICH)
        _send_digest_fuer_intervall(Intervall.TAEGLICH)
        self.assertEqual(self.send.call_count, 2)

    def test_fallback_to_mail_when_account_blocked(self):
        self.settings(kanal_mail=False, kanal_telegram=True)
        TelegramAccount.objects.update(blocked_at=timezone.now())
        _send_digest_fuer_intervall(Intervall.TAEGLICH)
        self.assertEqual(len(mail.outbox), 1)
        self.send.assert_not_called()

    def test_user_without_address_is_skipped(self):
        self.user.email = ''
        self.user.save()
        self.settings(kanal_mail=True, kanal_telegram=False)
        self.assertEqual(_send_digest_fuer_intervall(Intervall.TAEGLICH), 0)

    def test_singular_notice(self):
        Nachricht.objects.filter(empfaenger=self.user).exclude(
            pk=Nachricht.objects.filter(empfaenger=self.user).first().pk).delete()
        self.settings(kanal_mail=False, kanal_telegram=True)
        _send_digest_fuer_intervall(Intervall.TAEGLICH)
        self.assertIn('1 ungelesene Nachricht ', self.send.call_args[0][1])
