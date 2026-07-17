"""Tests für Benachrichtigungseinstellung + Digest-/Sofort-Mail-Logik (Issue #100)."""
import datetime

from django.core import mail
from django.test import override_settings
from django.utils import timezone

from nachrichten.models import Benachrichtigungseinstellung, Nachricht
from nachrichten.tasks import _send_digest_fuer_intervall, _send_immediate_notification
from tests_base import BaseAPITestCase

NACHRICHTEN_URL = '/api/nachrichten'
PROFILE_URL = '/api/auth/profile'
ME_URL = '/api/auth/me'


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class SendImmediateNotificationTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.sender = self.make_user('sender', email='sender@test.de')
        self.empfaenger = self.make_user('empfaenger', email='empfaenger@test.de')

    def test_sendet_mail_ohne_klartext_bei_explizitem_sofort(self):
        Benachrichtigungseinstellung.objects.create(
            user=self.empfaenger, intervall=Benachrichtigungseinstellung.Intervall.SOFORT,
        )
        n = Nachricht.objects.create(
            sender=self.sender, empfaenger=self.empfaenger, betreff='Geheim', text='Vertraulicher Inhalt',
        )
        _send_immediate_notification(n.id)
        self.assertEqual(len(mail.outbox), 1)
        gesendete_mail = mail.outbox[0]
        self.assertEqual(gesendete_mail.to, ['empfaenger@test.de'])
        self.assertNotIn('Vertraulicher Inhalt', gesendete_mail.body)
        self.assertNotIn('Geheim', gesendete_mail.body)

    def test_keine_sofort_mail_ohne_explizite_einstellung(self):
        # Kein Benachrichtigungseinstellung-Datensatz -> Fallback TAEGLICH, keine Sofort-Mail
        # (Default seit User-Feedback: Mailserver soll nicht bei jeder Nachricht belastet werden)
        n = Nachricht.objects.create(sender=self.sender, empfaenger=self.empfaenger, betreff='A', text='x')
        _send_immediate_notification(n.id)
        self.assertEqual(len(mail.outbox), 0)

    def test_keine_mail_bei_anderem_intervall(self):
        Benachrichtigungseinstellung.objects.create(
            user=self.empfaenger, intervall=Benachrichtigungseinstellung.Intervall.TAEGLICH,
        )
        n = Nachricht.objects.create(sender=self.sender, empfaenger=self.empfaenger, betreff='A', text='x')
        _send_immediate_notification(n.id)
        self.assertEqual(len(mail.outbox), 0)

    def test_keine_mail_ohne_empfaenger_email(self):
        empfaenger_ohne_mail = self.make_user('kein_mail_user')
        empfaenger_ohne_mail.email = ''
        empfaenger_ohne_mail.save()
        n = Nachricht.objects.create(sender=self.sender, empfaenger=empfaenger_ohne_mail, betreff='A', text='x')
        _send_immediate_notification(n.id)
        self.assertEqual(len(mail.outbox), 0)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class DigestTaskTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.sender = self.make_user('sender', email='sender@test.de')
        self.empfaenger = self.make_user('empfaenger', email='empfaenger@test.de')
        self.einstellung = Benachrichtigungseinstellung.objects.create(
            user=self.empfaenger, intervall=Benachrichtigungseinstellung.Intervall.TAEGLICH,
        )

    def test_buendelt_mehrere_ungelesene_nachrichten_in_einer_mail(self):
        Nachricht.objects.create(sender=self.sender, empfaenger=self.empfaenger, betreff='A', text='x')
        Nachricht.objects.create(sender=self.sender, empfaenger=self.empfaenger, betreff='B', text='y')
        versendet = _send_digest_fuer_intervall(Benachrichtigungseinstellung.Intervall.TAEGLICH)
        self.assertEqual(versendet, 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('2', mail.outbox[0].body)

    def test_ignoriert_bereits_benachrichtigte_nachrichten(self):
        self.einstellung.letzte_benachrichtigung_am = timezone.now()
        self.einstellung.save()
        alte_nachricht = Nachricht.objects.create(
            sender=self.sender, empfaenger=self.empfaenger, betreff='Alt', text='x',
        )
        Nachricht.objects.filter(pk=alte_nachricht.pk).update(
            erstellt_am=timezone.now() - datetime.timedelta(hours=2)
        )
        versendet = _send_digest_fuer_intervall(Benachrichtigungseinstellung.Intervall.TAEGLICH)
        self.assertEqual(versendet, 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_ignoriert_anderes_intervall(self):
        Nachricht.objects.create(sender=self.sender, empfaenger=self.empfaenger, betreff='A', text='x')
        versendet = _send_digest_fuer_intervall(Benachrichtigungseinstellung.Intervall.WOECHENTLICH)
        self.assertEqual(versendet, 0)

    def test_aktualisiert_letzte_benachrichtigung_auch_ohne_neue_nachrichten(self):
        vorher = self.einstellung.letzte_benachrichtigung_am
        _send_digest_fuer_intervall(Benachrichtigungseinstellung.Intervall.TAEGLICH)
        self.einstellung.refresh_from_db()
        self.assertNotEqual(self.einstellung.letzte_benachrichtigung_am, vorher)
        self.assertIsNotNone(self.einstellung.letzte_benachrichtigung_am)


class ProfilBenachrichtigungsintervallTests(BaseAPITestCase):

    def test_default_ist_taeglich(self):
        user = self.make_user('profuser', email='p@test.de')
        r = self.get(ME_URL, user=user)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['benachrichtigungsintervall'], 'TAEGLICH')

    def test_intervall_aendern(self):
        user = self.make_user('profuser2', email='p2@test.de')
        r = self.patch_json(PROFILE_URL, {'benachrichtigungsintervall': 'WOECHENTLICH'}, user=user)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['benachrichtigungsintervall'], 'WOECHENTLICH')
        einstellung = Benachrichtigungseinstellung.objects.get(user=user)
        self.assertEqual(einstellung.intervall, 'WOECHENTLICH')

    def test_ungueltiges_intervall_abgelehnt(self):
        user = self.make_user('profuser3', email='p3@test.de')
        r = self.patch_json(PROFILE_URL, {'benachrichtigungsintervall': 'UNGUELTIG'}, user=user)
        self.assertEqual(r.status_code, 400)

    def test_wird_automatisch_mit_default_angelegt(self):
        user = self.make_user('profuser4', email='p4@test.de')
        self.assertFalse(Benachrichtigungseinstellung.objects.filter(user=user).exists())
        self.get(ME_URL, user=user)
        self.assertTrue(Benachrichtigungseinstellung.objects.filter(user=user).exists())
        self.assertEqual(
            Benachrichtigungseinstellung.objects.get(user=user).intervall,
            Benachrichtigungseinstellung.Intervall.TAEGLICH,
        )
