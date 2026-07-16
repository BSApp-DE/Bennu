"""Tests für die zentrale Mail-Ratenbegrenzung (backend/mail_utils.py)."""
from unittest.mock import patch

from django.core import mail
from django.test import TestCase, override_settings
from huey.contrib.djhuey import HUEY

from backend.mail_utils import send_mail_task, send_mail_rate_limited


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class MailRateLimitTests(TestCase):

    def setUp(self):
        super().setUp()
        # Zähler zwischen Tests zurücksetzen — HUEY ist ein Prozess-weites Singleton,
        # der Zähler würde sonst über Testfälle hinweg erhalten bleiben.
        HUEY.rate_limit('mail', 1, 60).reset()

    def tearDown(self):
        HUEY.rate_limit('mail', 1, 60).reset()
        super().tearDown()

    def test_ohne_limit_werden_alle_mails_gesendet(self):
        with patch('backend.mail_utils._MAIL_RATE_LIMIT', 0):
            send_mail_task('A', 'Text A', ['a@test.de'])
            send_mail_task('B', 'Text B', ['b@test.de'])
        self.assertEqual(len(mail.outbox), 2)

    def test_limit_erreicht_unterdrueckt_weitere_mails_im_selben_fenster(self):
        with patch('backend.mail_utils._MAIL_RATE_LIMIT', 1), \
                patch('backend.mail_utils._MAIL_RATE_LIMIT_WINDOW_SECONDS', 60):
            send_mail_task('A', 'Text A', ['a@test.de'])
            send_mail_task('B', 'Text B', ['b@test.de'])
        # Nur die erste Mail im Fenster wird sofort gesendet — die zweite wird von Huey
        # verzögert nachgeplant statt verworfen (siehe huey.api.Huey._execute).
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, 'A')

    def test_send_mail_rate_limited_ist_die_oeffentliche_einstiegsstelle(self):
        with patch('backend.mail_utils._MAIL_RATE_LIMIT', 0):
            send_mail_rate_limited('Betreff', 'Inhalt', ['x@test.de'])
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['x@test.de'])
