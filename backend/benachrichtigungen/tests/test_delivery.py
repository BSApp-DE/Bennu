"""Zustellung, Kanal-Adapter, Auslöser und Erinnerung (Issue #212)."""
import datetime
import json
from unittest import mock

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from huey.contrib.djhuey import HUEY

from benachrichtigungen import tasks, triggers
from benachrichtigungen.channels import base, telegram
from benachrichtigungen.channels.telegram_adapter import TelegramChannel
from benachrichtigungen.dispatch import emit_event
from benachrichtigungen.models import (
    DeliveryLog, EventType, NotificationEvent, PublicSubscription, TelegramAccount,
)
from benachrichtigungen.notices import build_notice
from nachrichten.models import Benachrichtigungseinstellung
from tests_base import BaseAPITestCase
from wettkampf.models import Liga, Match, Veranstaltung, WettkampftagToken

ALL_TYPES = [EventType.MATCH_FINAL, EventType.MATCHDAY_RESULT, EventType.MATCHDAY_REMINDER]


@override_settings(TELEGRAM_BOT_TOKEN='tok', FRONTEND_URL='https://liga.example.org/',
                   HUEY={'immediate': True})
class Base(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        base.register(TelegramChannel())
        self.region = self.make_region()
        self.liga = self.make_liga(name='Kreisliga', region=self.region, modus=Liga.Modus.SATZSYSTEM)
        self.ev = self.make_veranstaltung(liga=self.liga, phase=Veranstaltung.Phase.LAUFEND)
        self.day = self.make_wettkampftag(self.ev, tag=1)
        self.v1 = self.make_verein(name='SV Eins', identifier='eins', region=self.region)
        self.v2 = self.make_verein(name='SV Zwei', identifier='zwei', region=self.region)
        self.v3 = self.make_verein(name='SV Drei', identifier='drei', region=self.region)
        self.t1 = self.make_mannschaft(self.v1, self.ev)
        self.t2 = self.make_mannschaft(self.v2, self.ev, nummer=2)
        self.home = Match.objects.create(wettkampftag=self.day, nr=1, begegnung=1,
                                         mannschaft=self.t1, scheibennummer=1)
        self.away = Match.objects.create(wettkampftag=self.day, nr=1, begegnung=1,
                                         mannschaft=self.t2, scheibennummer=2)
        self.sent = mock.patch.object(telegram, 'send_message')
        self.send = self.sent.start()
        self.addCleanup(self.sent.stop)

    def account(self, chat_id, **sub):
        acc = TelegramAccount.objects.create(chat_id=chat_id)
        if sub:
            self.subscribe(acc, **sub)
        return acc

    def subscribe(self, acc, event_types=None, confirmed=True, **target):
        return PublicSubscription.objects.create(
            account=acc, event_types=event_types or ALL_TYPES,
            confirmed_at=timezone.now() if confirmed else None, **target)

    def decide(self, sp=(6, 3), mp=(2, 0)):
        for m, s, p in ((self.home, sp[0], mp[0]), (self.away, sp[1], mp[1])):
            m.satzpunkte, m.matchpunkte = s, p
            m.save()

    def match_event(self, **kw):
        return NotificationEvent.objects.create(
            type=kw.pop('type', EventType.MATCH_FINAL), league=self.liga, match=self.home,
            match_day=self.day, dedupe_key=kw.pop('key', 'k'), **kw)

    def recipients(self, event):
        return [r.ref for r in TelegramChannel().resolve_recipients(event)]


class RecipientTests(Base):
    def test_league_subscriber_gets_event_club_subscriber_only_if_participating(self):
        a_liga = self.account(1, league=self.liga)
        a_v1 = self.account(2, club=self.v1)   # Heimverein
        a_v2 = self.account(3, club=self.v2)   # Gastverein
        a_v3 = self.account(4, club=self.v3)   # nimmt nicht teil
        refs = self.recipients(self.match_event())
        self.assertEqual(sorted(refs), sorted(str(a.pk) for a in (a_liga, a_v1, a_v2)))
        self.assertNotIn(str(a_v3.pk), refs)

    def test_matchday_events_use_all_teams_of_the_event(self):
        a_v1 = self.account(2, club=self.v1)
        a_v3 = self.account(4, club=self.v3)
        event = NotificationEvent.objects.create(
            type=EventType.MATCHDAY_REMINDER, league=self.liga, match_day=self.day, dedupe_key='r')
        self.assertEqual(self.recipients(event), [str(a_v1.pk)])
        self.assertNotIn(str(a_v3.pk), self.recipients(event))

    def test_blocked_unconfirmed_and_wrong_type_are_skipped(self):
        blocked = self.account(1, league=self.liga)
        blocked.blocked_at = timezone.now()
        blocked.save()
        acc = self.account(2)
        self.subscribe(acc, league=self.liga, confirmed=False)
        acc3 = self.account(3)
        self.subscribe(acc3, league=self.liga, event_types=[EventType.MATCHDAY_RESULT])
        ok = self.account(4, league=self.liga)
        self.assertEqual(self.recipients(self.match_event()), [str(ok.pk)])

    def test_account_with_two_matching_subscriptions_is_listed_once(self):
        acc = self.account(1, league=self.liga)
        self.subscribe(acc, club=self.v1)
        self.assertEqual(self.recipients(self.match_event()), [str(acc.pk)])

    def test_internal_message_needs_telegram_channel_selected(self):
        user = self.make_user('u1')
        acc = TelegramAccount.objects.create(chat_id=9, user=user)
        event = NotificationEvent.objects.create(
            type=EventType.INTERNAL_MESSAGE, recipient_user=user, dedupe_key='im')
        self.assertEqual(self.recipients(event), [])
        Benachrichtigungseinstellung.objects.create(user=user, kanal_telegram=True)
        self.assertEqual(self.recipients(event), [str(acc.pk)])
        self.assertNotIn('Nachricht von', build_notice(event).text)

    @override_settings(TELEGRAM_BOT_TOKEN='')
    def test_channel_disabled_without_token(self):
        self.assertEqual(base.get_channels(), [])


class NoticeTests(Base):
    def test_match_notice_has_public_data_and_link(self):
        self.decide()
        n = build_notice(self.match_event())
        self.assertIn('SV Eins 6:3 SV Zwei 2', n.text)
        self.assertEqual(n.url, f'https://liga.example.org/ligen/{self.liga.pk}/match/{self.home.pk}')

    def test_matchday_and_reminder_notices(self):
        result = NotificationEvent.objects.create(
            type=EventType.MATCHDAY_RESULT, league=self.liga, match_day=self.day, dedupe_key='a')
        self.assertIn('Tabelle', build_notice(result).text)
        self.assertEqual(build_notice(result).url, f'https://liga.example.org/ligen/{self.liga.pk}')
        self.day.ortsname, self.day.beginn = 'Schützenhaus', '10:00'
        self.day.save()
        rem = NotificationEvent.objects.create(
            type=EventType.MATCHDAY_REMINDER, league=self.liga, match_day=self.day, dedupe_key='b')
        self.assertIn('Morgen ist Wettkampftag 1', build_notice(rem).text)
        self.assertIn('Schützenhaus, Beginn 10:00', build_notice(rem).text)


class DeliverTests(Base):
    def setUp(self):
        super().setUp()
        self.decide()
        self.acc = self.account(1, league=self.liga)
        self.event = self.match_event()
        self.log = DeliveryLog.objects.create(event=self.event, channel='TELEGRAM',
                                              recipient_ref=str(self.acc.pk))

    def refresh(self):
        self.log.refresh_from_db()
        return self.log

    def test_success_marks_sent_and_sends_text_with_link(self):
        self.assertEqual(tasks.deliver(self.log.pk), ('sent', 0))
        self.assertEqual(self.refresh().status, DeliveryLog.Status.SENT)
        self.assertEqual(self.log.attempts, 1)
        chat_id, text = self.send.call_args[0]
        self.assertEqual(chat_id, 1)
        self.assertIn('/ligen/', self.send.call_args[1]['url_button'][1])

    def test_only_pending_is_processed(self):
        tasks.deliver(self.log.pk)
        self.assertEqual(tasks.deliver(self.log.pk), ('noop', 0))
        self.assertEqual(self.send.call_count, 1)
        self.assertEqual(tasks.deliver(99999), ('noop', 0))

    def test_blocked_marks_account_and_does_not_retry(self):
        self.send.side_effect = telegram.TelegramBlocked('x')
        self.assertEqual(tasks.deliver(self.log.pk), ('failed', 0))
        self.assertEqual(self.refresh().status, DeliveryLog.Status.FAILED)
        self.assertEqual(self.log.error_code, 'blocked')
        self.acc.refresh_from_db()
        self.assertIsNotNone(self.acc.blocked_at)
        self.assertEqual(self.send.call_count, 1)

    def test_already_blocked_account_is_skipped_without_sending(self):
        self.acc.blocked_at = timezone.now()
        self.acc.save()
        self.assertEqual(tasks.deliver(self.log.pk), ('skipped', 0))
        self.send.assert_not_called()

    def test_deleted_account_is_skipped(self):
        self.acc.delete()
        self.assertEqual(tasks.deliver(self.log.pk)[0], 'skipped')

    def test_rate_limited_honors_retry_after(self):
        self.send.side_effect = telegram.TelegramRateLimited(90)
        self.assertEqual(tasks.deliver(self.log.pk), ('retry', 90))
        self.assertEqual(self.refresh().status, DeliveryLog.Status.PENDING)
        self.assertEqual(self.log.error_code, 'rate_limited')

    def test_short_retry_after_never_undercuts_backoff(self):
        self.send.side_effect = telegram.TelegramRateLimited(1)
        self.assertEqual(tasks.deliver(self.log.pk), ('retry', tasks.backoff_seconds(1)))

    def test_error_retries_with_exponential_backoff_then_fails(self):
        self.send.side_effect = telegram.TelegramError('boom')
        self.assertEqual(tasks.deliver(self.log.pk), ('retry', 30))
        self.assertEqual(tasks.deliver(self.log.pk), ('retry', 60))
        self.assertEqual(tasks.deliver(self.log.pk), ('failed', 0))
        self.assertEqual(self.refresh().status, DeliveryLog.Status.FAILED)
        self.assertEqual(self.log.attempts, tasks.MAX_ATTEMPTS)
        self.assertEqual(self.log.error_code, 'error_TelegramError')

    def test_backoff_values(self):
        self.assertEqual([tasks.backoff_seconds(n) for n in (1, 2, 3)], [30, 60, 120])

    def test_error_code_never_contains_message(self):
        self.send.side_effect = RuntimeError('geheimer token 123:ABC')
        tasks.deliver(self.log.pk)
        self.assertNotIn('123', self.refresh().error_code)

    def test_throttle_defers_without_counting_attempt(self):
        with mock.patch.object(tasks, 'acquire_send_slot', return_value=False):
            self.assertEqual(tasks.deliver(self.log.pk), ('throttled', 1))
        self.assertEqual(self.refresh().attempts, 0)
        self.send.assert_not_called()

    def test_send_slot_limits_per_second(self):
        with mock.patch.object(tasks.time, 'time', return_value=1000.0):
            results = [tasks.acquire_send_slot() for _ in range(tasks.SEND_RATE_PER_SECOND + 3)]
        self.assertEqual(results.count(True), tasks.SEND_RATE_PER_SECOND)
        with mock.patch.object(tasks.time, 'time', return_value=1001.0):
            self.assertTrue(tasks.acquire_send_slot())

    @override_settings(TELEGRAM_BOT_TOKEN='')
    def test_disabled_channel_is_skipped(self):
        self.assertEqual(tasks.deliver(self.log.pk), ('skipped', 0))
        self.assertEqual(self.refresh().error_code, 'channel_disabled')

    def test_task_wrapper_reschedules_retry_but_not_in_immediate_mode(self):
        self.send.side_effect = telegram.TelegramError('boom')
        with mock.patch.object(tasks.send_notification_task, 'schedule') as schedule:
            tasks.send_notification_task(self.log.pk)  # Immediate-Modus
            schedule.assert_not_called()
        self.log.status = DeliveryLog.Status.PENDING
        self.log.attempts = 0
        self.log.save()
        with override_settings(HUEY={'immediate': False}), \
                mock.patch.object(tasks, 'deliver', return_value=('retry', 30)), \
                mock.patch.object(tasks.send_notification_task, 'schedule') as schedule:
            tasks._schedule_send(self.log.pk, 30)
            schedule.assert_called_once_with(args=(self.log.pk,), delay=30)

    def test_no_content_or_token_in_logs(self):
        self.send.side_effect = RuntimeError('tok')
        self.log.attempts = tasks.MAX_ATTEMPTS - 1
        self.log.save()
        with self.assertLogs('benachrichtigungen', level='WARNING') as logs:
            tasks.deliver(self.log.pk)
        out = '\n'.join(logs.output)
        self.assertNotIn('tok', out.replace('token', ''))
        self.assertNotIn('SV Eins', out)


class FanOutTests(Base):
    def test_fan_out_creates_one_log_per_recipient_and_sends(self):
        self.decide()
        self.account(1, league=self.liga)
        self.account(2, club=self.v1)
        event = self.match_event()
        self.assertEqual(tasks.fan_out_event(event.pk), 2)
        self.assertEqual(DeliveryLog.objects.filter(status=DeliveryLog.Status.SENT).count(), 2)
        self.assertEqual(tasks.fan_out_event(event.pk), 0)  # idempotent
        self.assertEqual(self.send.call_count, 2)
        self.assertEqual(tasks.fan_out_event(99999), 0)


@override_settings(NOTIFICATION_TRIGGERS=True)
class TriggerTests(Base):
    def setUp(self):
        super().setUp()
        self.fan = mock.patch.object(triggers, 'fan_out_event_task')
        self.fan_out = self.fan.start()
        self.addCleanup(self.fan.stop)

    def types(self):
        return sorted(NotificationEvent.objects.values_list('type', flat=True))

    def test_undecided_match_creates_no_event(self):
        triggers.notify_match_saved(self.home, self.away)
        self.assertEqual(NotificationEvent.objects.count(), 0)

    def test_decided_match_creates_match_final_and_matchday_result(self):
        self.decide()
        triggers.notify_match_saved(self.home, self.away)
        self.assertEqual(self.types(), ['MATCHDAY_RESULT', 'MATCH_FINAL'])
        self.assertEqual(self.fan_out.call_count, 2)
        event = NotificationEvent.objects.get(type=EventType.MATCH_FINAL)
        self.assertEqual((event.league_id, event.match_id, event.match_day_id),
                         (self.liga.pk, self.home.pk, self.day.pk))

    def test_resave_with_same_result_does_not_resend(self):
        self.decide()
        triggers.notify_match_saved(self.home, self.away)
        triggers.notify_match_saved(self.away, self.home)  # Reihenfolge egal
        self.assertEqual(NotificationEvent.objects.count(), 2)
        self.assertEqual(self.fan_out.call_count, 2)

    def test_corrected_result_creates_new_events(self):
        self.decide()
        triggers.notify_match_saved(self.home, self.away)
        self.decide(sp=(3, 6), mp=(0, 2))
        triggers.notify_match_saved(self.home, self.away)
        self.assertEqual(NotificationEvent.objects.count(), 4)

    def test_matchday_result_only_when_all_matches_decided(self):
        other_home = Match.objects.create(wettkampftag=self.day, nr=2, begegnung=2,
                                          mannschaft=self.t1, scheibennummer=1)
        Match.objects.create(wettkampftag=self.day, nr=2, begegnung=2,
                             mannschaft=self.t2, scheibennummer=2)
        self.decide()
        triggers.notify_match_saved(self.home, self.away)
        self.assertEqual(self.types(), ['MATCH_FINAL'])
        self.assertTrue(other_home.pk)

    def test_off_without_enabled_channel(self):
        self.decide()
        with override_settings(TELEGRAM_BOT_TOKEN=''):
            triggers.notify_match_saved(self.home, self.away)
        self.assertEqual(NotificationEvent.objects.count(), 0)

    def test_failure_never_raises(self):
        self.decide()
        with mock.patch.object(triggers, 'emit_event', side_effect=RuntimeError('db down')):
            with self.assertLogs('benachrichtigungen', level='ERROR'):
                triggers.notify_match_saved(self.home, self.away)

    @override_settings(NOTIFICATION_TRIGGERS=None)
    def test_off_in_test_suite_by_default(self):
        self.decide()
        triggers.notify_match_saved(self.home, self.away)
        self.assertEqual(NotificationEvent.objects.count(), 0)


@override_settings(NOTIFICATION_TRIGGERS=True)
class WiringTests(Base):
    """Die Auslöser hängen an Schusszettel- und Extern-Speicherung und brechen sie nie."""

    def _schusszettel(self):
        return self.post_json('/api/schusszettel', {
            'match_home': {'id': self.home.id, 'volleys': []},
            'match_away': {'id': self.away.id, 'volleys': []},
        }, self.make_staff())

    def test_schusszettel_calls_trigger(self):
        with mock.patch.object(triggers, 'fan_out_event_task'), \
                mock.patch('benachrichtigungen.triggers.notify_match_saved') as notify:
            r = self._schusszettel()
        self.assertEqual(r.status_code, 200, r.content)
        notify.assert_called_once()

    def test_schusszettel_survives_trigger_failure(self):
        with mock.patch.object(triggers, '_notify_match_saved', side_effect=RuntimeError('boom')), \
                self.assertLogs('benachrichtigungen', level='ERROR'):
            r = self._schusszettel()
        self.assertEqual(r.status_code, 200, r.content)

    def test_extern_match_patch_calls_trigger(self):
        self.day.datum = datetime.date.today()
        self.day.save()
        token = WettkampftagToken.create_for(self.day, None)
        token.save()
        with mock.patch('benachrichtigungen.triggers.notify_match_saved') as notify:
            r = self.client.patch(
                f'/api/extern/matches/{self.home.id}', data=json.dumps({'passen': []}),
                content_type='application/json', HTTP_AUTHORIZATION=f'Bearer {token.token}')
        self.assertEqual(r.status_code, 200, r.content)
        notify.assert_called_once()


class ReminderTests(Base):
    def setUp(self):
        super().setUp()
        self.today = datetime.date(2026, 11, 20)
        self.fan = mock.patch.object(tasks, 'fan_out_event_task')
        self.fan_out = self.fan.start()
        self.addCleanup(self.fan.stop)

    def test_selects_only_matchdays_of_tomorrow_in_any_phase(self):
        self.day.datum = self.today + datetime.timedelta(days=1)
        self.day.save()
        planned = self.make_veranstaltung(name='Geplant', liga=self.liga, sportjahr=2024,
                                          phase=Veranstaltung.Phase.GEPLANT)
        d2 = self.make_wettkampftag(planned)
        d2.datum = self.today + datetime.timedelta(days=1)
        d2.save()
        d3 = self.make_wettkampftag(self.ev, tag=2)
        d3.datum = self.today + datetime.timedelta(days=2)
        d3.save()
        self.assertEqual(tasks.create_matchday_reminders(self.today), 2)
        self.assertEqual(sorted(NotificationEvent.objects.values_list('match_day_id', flat=True)),
                         sorted([self.day.pk, d2.pk]))

    def test_runs_once_per_day_and_date(self):
        self.day.datum = self.today + datetime.timedelta(days=1)
        self.day.save()
        self.assertEqual(tasks.create_matchday_reminders(self.today), 1)
        self.assertEqual(tasks.create_matchday_reminders(self.today), 0)
        self.assertEqual(self.fan_out.call_count, 1)
        self.day.datum = self.today + datetime.timedelta(days=2)  # verschoben → neue Erinnerung
        self.day.save()
        self.assertEqual(tasks.create_matchday_reminders(self.today + datetime.timedelta(days=1)), 1)

    @override_settings(TELEGRAM_BOT_TOKEN='')
    def test_nothing_without_enabled_channel(self):
        self.day.datum = self.today + datetime.timedelta(days=1)
        self.day.save()
        self.assertEqual(tasks.create_matchday_reminders(self.today), 0)
        self.assertEqual(NotificationEvent.objects.count(), 0)

    def test_end_to_end_reaches_subscribers(self):
        self.fan.stop()
        self.addCleanup(self.fan.start)
        self.day.datum = self.today + datetime.timedelta(days=1)
        self.day.save()
        self.account(1, league=self.liga)
        self.account(2, club=self.v3)  # nimmt nicht teil
        tasks.create_matchday_reminders(self.today)
        self.assertEqual(self.send.call_count, 1)
        self.assertEqual(self.send.call_args[0][0], 1)

    def test_periodic_task_is_registered_in_huey(self):
        names = [c.__name__ if hasattr(c, '__name__') else str(c) for c in HUEY._registry._registry.values()]
        self.assertTrue(any('matchday_reminders_task' in str(n) for n in HUEY._registry._registry), names)


@override_settings(TELEGRAM_BOT_TOKEN='tok')
class RateLimitClientTests(BaseAPITestCase):
    def _resp(self, status, body):
        return mock.Mock(status=status, data=body)

    def test_429_exposes_retry_after(self):
        body = b'{"ok": false, "error_code": 429, "parameters": {"retry_after": 17}}'
        with mock.patch.object(telegram._http, 'request', return_value=self._resp(429, body)):
            with self.assertRaises(telegram.TelegramRateLimited) as ctx:
                telegram.send_message(1, 'x')
        self.assertEqual(ctx.exception.retry_after, 17)

    def test_429_without_parameters_defaults_to_one_second(self):
        with mock.patch.object(telegram._http, 'request', return_value=self._resp(429, b'kaputt')):
            with self.assertRaises(telegram.TelegramRateLimited) as ctx:
                telegram.send_message(1, 'x')
        self.assertEqual(ctx.exception.retry_after, 1)
