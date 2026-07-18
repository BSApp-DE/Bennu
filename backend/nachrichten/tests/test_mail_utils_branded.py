"""Tests für das HTML-Email-Template-System (Issue #120): `send_branded_mail()`,
`send_branded_mail_rate_limited()` und Rendering der vier Kind-Templates."""
import io
from contextlib import redirect_stdout
from unittest.mock import patch

from django.core import mail
from django.template.loader import render_to_string
from django.test import TestCase, override_settings
from huey.contrib.djhuey import HUEY

from backend.mail_utils import send_branded_mail, send_branded_mail_rate_limited


class TemplateRenderingTests(TestCase):

    def test_mfa_otp_template_rendert_code(self):
        html = render_to_string('emails/mfa_otp.html', {
            'username': 'erika', 'code': '123456', 'frontend_url': 'http://x.test',
        })
        self.assertIn('erika', html)
        self.assertIn('123456', html)
        self.assertIn('cid:logo@bsapp', html)

    def test_einladung_template_rendert_link_und_ablauf(self):
        html = render_to_string('emails/einladung.html', {
            'verein_name': 'TV Test', 'rolle': 'Sportleiter', 'token': 'abc123',
            'ablauf_tage': 7, 'frontend_url': 'http://x.test',
        })
        self.assertIn('TV Test', html)
        self.assertIn('Sportleiter', html)
        self.assertIn('http://x.test/einladung/abc123', html)
        self.assertIn('7 Tage', html)

    def test_nachricht_sofort_template_rendert_ohne_klartext(self):
        html = render_to_string('emails/nachricht_sofort.html', {
            'username': 'erika', 'frontend_url': 'http://x.test',
        })
        self.assertIn('erika', html)
        self.assertIn('http://x.test/nachrichten', html)

    def test_nachricht_digest_template_rendert_anzahl(self):
        html = render_to_string('emails/nachricht_digest.html', {
            'username': 'erika', 'anzahl': 3, 'frontend_url': 'http://x.test',
        })
        self.assertIn('erika', html)
        self.assertIn('3', html)
        self.assertIn('http://x.test/nachrichten', html)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class SendBrandedMailTests(TestCase):

    def test_sendet_html_alternative_und_plain_text_fallback(self):
        send_branded_mail(
            subject='Test-Betreff',
            template_name='emails/mfa_otp.html',
            context={'username': 'erika', 'code': '654321'},
            recipient_list=['erika@test.de'],
        )
        self.assertEqual(len(mail.outbox), 1)
        msg = mail.outbox[0]
        self.assertEqual(msg.subject, 'Test-Betreff')
        self.assertEqual(msg.to, ['erika@test.de'])
        self.assertIn('654321', msg.body)
        self.assertNotIn('<', msg.body)  # Plain-Text-Fallback enthält kein HTML-Markup
        self.assertEqual(len(msg.alternatives), 1)
        html_content, mimetype = msg.alternatives[0]
        self.assertEqual(mimetype, 'text/html')
        self.assertIn('654321', html_content)

    def test_bettet_logo_als_cid_attachment_ein(self):
        send_branded_mail(
            subject='Test-Betreff',
            template_name='emails/mfa_otp.html',
            context={'username': 'erika', 'code': '111111'},
            recipient_list=['erika@test.de'],
        )
        msg = mail.outbox[0]
        self.assertEqual(len(msg.attachments), 1)
        attachment = msg.attachments[0]
        self.assertEqual(attachment['Content-ID'], '<logo@bsapp>')
        self.assertEqual(attachment.get_content_type(), 'image/png')
        self.assertIn('inline', attachment['Content-Disposition'])

    def test_konsolen_backend_laesst_logo_weg_fuer_lesbare_dev_ausgabe(self):
        """Das Konsolen-Backend (Dev-Default) druckt die komplette MIME-Struktur inkl.
        base64-Anhängen ins Terminal — ohne das Logo bleibt z.B. der TOTP-Code im
        Plain-Text-Teil direkt lesbar, statt in >600 Zeilen Base64 unterzugehen."""
        buf = io.StringIO()
        with override_settings(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend'):
            with redirect_stdout(buf):
                send_branded_mail(
                    subject='Dein BSApp-Liga Anmeldecode',
                    template_name='emails/mfa_otp.html',
                    context={'username': 'erika', 'code': '424242'},
                    recipient_list=['erika@test.de'],
                )
        output = buf.getvalue()
        self.assertIn('424242', output)
        self.assertNotIn('Content-ID', output)
        self.assertLess(len(output.splitlines()), 200)

    def test_frontend_url_wird_automatisch_in_context_ergaenzt(self):
        send_branded_mail(
            subject='Test-Betreff',
            template_name='emails/nachricht_sofort.html',
            context={'username': 'erika'},
            recipient_list=['erika@test.de'],
        )
        html_content, _ = mail.outbox[0].alternatives[0]
        from django.conf import settings
        self.assertIn(settings.FRONTEND_URL, html_content)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class SendBrandedMailRateLimitedTests(TestCase):

    def setUp(self):
        super().setUp()
        HUEY.rate_limit('mail', 1, 60).reset()

    def tearDown(self):
        HUEY.rate_limit('mail', 1, 60).reset()
        super().tearDown()

    def test_ohne_limit_werden_alle_mails_gesendet(self):
        with patch('backend.mail_utils._MAIL_RATE_LIMIT', 0):
            send_branded_mail_rate_limited(
                'A', 'emails/nachricht_sofort.html', {'username': 'a'}, ['a@test.de'],
            )
            send_branded_mail_rate_limited(
                'B', 'emails/nachricht_sofort.html', {'username': 'b'}, ['b@test.de'],
            )
        self.assertEqual(len(mail.outbox), 2)

    def test_limit_erreicht_unterdrueckt_weitere_mails_im_selben_fenster(self):
        with patch('backend.mail_utils._MAIL_RATE_LIMIT', 1), \
                patch('backend.mail_utils._MAIL_RATE_LIMIT_WINDOW_SECONDS', 60):
            send_branded_mail_rate_limited(
                'A', 'emails/nachricht_sofort.html', {'username': 'a'}, ['a@test.de'],
            )
            send_branded_mail_rate_limited(
                'B', 'emails/nachricht_sofort.html', {'username': 'b'}, ['b@test.de'],
            )
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, 'A')
