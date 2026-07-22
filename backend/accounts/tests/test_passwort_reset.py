"""Tests für den Self-Service-Passwort-Reset (Issue #121)."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone

from accounts.models import PasswortResetToken
from tests_base import BaseAPITestCase

User = get_user_model()

VERGESSEN_URL = '/api/auth/passwort-vergessen'
VALIDIEREN_URL = '/api/auth/passwort-zuruecksetzen/{}'
RESET_URL = '/api/auth/passwort-zuruecksetzen/{}'
LOGIN_URL = '/api/auth/login'
REFRESH_URL = '/api/auth/token-refresh'


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class PasswortVergessenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        cache.clear()
        self.user = self.make_user('vergesslich', email='vergesslich@example.de')
        self.staff = User.objects.create_user(
            username='adminuser', email='admin@example.de', password='Testpass123!', is_staff=True,
        )

    def test_bekannte_email_sendet_mail_und_legt_token_an(self):
        r = self.post_json(VERGESSEN_URL, {'email': 'vergesslich@example.de'})
        self.assertEqual(r.status_code, 204)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('vergesslich@example.de', mail.outbox[0].to)
        self.assertTrue(PasswortResetToken.objects.filter(user=self.user).exists())

    def test_unbekannte_email_identische_response_kein_mailversand(self):
        r = self.post_json(VERGESSEN_URL, {'email': 'nichtvorhanden@example.de'})
        self.assertEqual(r.status_code, 204)
        self.assertEqual(len(mail.outbox), 0)

    def test_admin_email_identische_response_kein_mailversand(self):
        r = self.post_json(VERGESSEN_URL, {'email': 'admin@example.de'})
        self.assertEqual(r.status_code, 204)
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(PasswortResetToken.objects.filter(user=self.staff).exists())

    def test_inaktiver_user_identische_response_kein_mailversand(self):
        self.user.is_active = False
        self.user.save()
        r = self.post_json(VERGESSEN_URL, {'email': 'vergesslich@example.de'})
        self.assertEqual(r.status_code, 204)
        self.assertEqual(len(mail.outbox), 0)

    def test_alte_unverwendete_tokens_werden_invalidiert(self):
        self.post_json(VERGESSEN_URL, {'email': 'vergesslich@example.de'})
        erster_token = PasswortResetToken.objects.get(user=self.user).token
        self.post_json(VERGESSEN_URL, {'email': 'vergesslich@example.de'})
        self.assertFalse(PasswortResetToken.objects.filter(token=erster_token).exists())
        self.assertEqual(PasswortResetToken.objects.filter(user=self.user).count(), 1)

    def test_rate_limit_nach_ueberschreitung(self):
        for _ in range(5):
            r = self.post_json(VERGESSEN_URL, {'email': 'vergesslich@example.de'})
            self.assertEqual(r.status_code, 204)
        r = self.post_json(VERGESSEN_URL, {'email': 'vergesslich@example.de'})
        self.assertEqual(r.status_code, 429)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class PasswortResetValidierenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        # Issue #152: Rate-Limit-Zähler ist prozessweiter Cache-State, der ohne expliziten
        # Reset über Testmethoden hinweg bestehen bliebe (anders als die DB, die Django pro
        # Test transaktional zurückrollt) — sonst würden spätere Tests in dieser Klasse durch
        # akkumulierte Requests derselben Test-Client-IP fälschlich 429 statt des erwarteten
        # Status bekommen.
        cache.clear()
        self.user = self.make_user('tokentest', email='tokentest@example.de')

    def test_gueltiger_token(self):
        reset_token = PasswortResetToken.objects.create(user=self.user)
        r = self.get(VALIDIEREN_URL.format(reset_token.token))
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['valid'])

    def test_unbekannter_token(self):
        r = self.get(VALIDIEREN_URL.format('00000000-0000-0000-0000-000000000000'))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()['valid'])

    def test_fehlerhaft_formatierter_token(self):
        r = self.get(VALIDIEREN_URL.format('not-a-uuid'))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()['valid'])

    def test_abgelaufener_token(self):
        reset_token = PasswortResetToken.objects.create(user=self.user)
        reset_token.ablauf_zeit = timezone.now() - timedelta(minutes=1)
        reset_token.save(update_fields=['ablauf_zeit'])
        r = self.get(VALIDIEREN_URL.format(reset_token.token))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()['valid'])

    def test_bereits_verwendeter_token(self):
        reset_token = PasswortResetToken.objects.create(user=self.user, verwendet=True)
        r = self.get(VALIDIEREN_URL.format(reset_token.token))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()['valid'])

    def test_rate_limit_nach_ueberschreitung(self):
        for _ in range(10):
            r = self.get(VALIDIEREN_URL.format('00000000-0000-0000-0000-000000000000'))
            self.assertEqual(r.status_code, 200)
        r = self.get(VALIDIEREN_URL.format('00000000-0000-0000-0000-000000000000'))
        self.assertEqual(r.status_code, 429)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class PasswortResetDurchfuehrenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        cache.clear()  # Issue #152 — siehe Kommentar in PasswortResetValidierenTests.setUp
        self.user = self.make_user('resetuser', password='AltesPasswort123!', email='resetuser@example.de')

    def test_erfolgreicher_reset_setzt_neues_passwort(self):
        reset_token = PasswortResetToken.objects.create(user=self.user)
        r = self.post_json(RESET_URL.format(reset_token.token), {'new_password': 'NeuesSicheresPass123!', 'new_password_confirm': 'NeuesSicheresPass123!'})
        self.assertEqual(r.status_code, 204)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NeuesSicheresPass123!'))

    def test_reset_markiert_token_als_verwendet(self):
        reset_token = PasswortResetToken.objects.create(user=self.user)
        self.post_json(RESET_URL.format(reset_token.token), {'new_password': 'NeuesSicheresPass123!', 'new_password_confirm': 'NeuesSicheresPass123!'})
        reset_token.refresh_from_db()
        self.assertTrue(reset_token.verwendet)

    def test_token_kann_nicht_zweimal_verwendet_werden(self):
        reset_token = PasswortResetToken.objects.create(user=self.user)
        self.post_json(RESET_URL.format(reset_token.token), {'new_password': 'NeuesSicheresPass123!', 'new_password_confirm': 'NeuesSicheresPass123!'})
        r = self.post_json(RESET_URL.format(reset_token.token), {'new_password': 'NochEinPass123!', 'new_password_confirm': 'NochEinPass123!'})
        self.assertEqual(r.status_code, 400)

    def test_abgelaufener_token_400(self):
        reset_token = PasswortResetToken.objects.create(user=self.user)
        reset_token.ablauf_zeit = timezone.now() - timedelta(minutes=1)
        reset_token.save(update_fields=['ablauf_zeit'])
        r = self.post_json(RESET_URL.format(reset_token.token), {'new_password': 'NeuesSicheresPass123!', 'new_password_confirm': 'NeuesSicheresPass123!'})
        self.assertEqual(r.status_code, 400)

    def test_unbekannter_token_400(self):
        r = self.post_json(
            RESET_URL.format('00000000-0000-0000-0000-000000000000'),
            {'new_password': 'NeuesSicheresPass123!', 'new_password_confirm': 'NeuesSicheresPass123!'},
        )
        self.assertEqual(r.status_code, 400)

    def test_schwaches_passwort_400(self):
        reset_token = PasswortResetToken.objects.create(user=self.user)
        r = self.post_json(RESET_URL.format(reset_token.token), {'new_password': '123', 'new_password_confirm': '123'})
        self.assertEqual(r.status_code, 400)

    def test_reset_invalidiert_bestehende_sessions(self):
        # User ohne E-Mail (direkt über create_user, da make_user() bei leerem email einen
        # Default generiert) -> kein Mail-MFA -> Login setzt den Refresh-Cookie direkt, ohne
        # MFA-Zwischenschritt (analog test_refresh_token_blacklist.py).
        session_user = User.objects.create_user(
            username='sessionuser', email='', password='AltesPasswort123!',
        )
        login_r = self.post_json(LOGIN_URL, {'username': 'sessionuser', 'password': 'AltesPasswort123!'})
        self.assertEqual(login_r.status_code, 200)
        old_cookie = login_r.cookies.get('refresh_token').value

        reset_token = PasswortResetToken.objects.create(user=session_user)
        r = self.post_json(RESET_URL.format(reset_token.token), {'new_password': 'NeuesSicheresPass123!', 'new_password_confirm': 'NeuesSicheresPass123!'})
        self.assertEqual(r.status_code, 204)

        self.client.cookies['refresh_token'] = old_cookie
        replay = self.client.post(REFRESH_URL)
        self.assertEqual(replay.status_code, 401)

    def test_passwoerter_ungleich_422(self):
        reset_token = PasswortResetToken.objects.create(user=self.user)
        r = self.post_json(
            RESET_URL.format(reset_token.token),
            {'new_password': 'NeuesSicheresPass123!', 'new_password_confirm': 'AnderesPass123!'},
        )
        self.assertEqual(r.status_code, 422)

    def test_rate_limit_nach_ueberschreitung(self):
        for _ in range(10):
            r = self.post_json(
                RESET_URL.format('00000000-0000-0000-0000-000000000000'),
                {'new_password': 'NeuesSicheresPass123!', 'new_password_confirm': 'NeuesSicheresPass123!'},
            )
            self.assertEqual(r.status_code, 400)
        r = self.post_json(
            RESET_URL.format('00000000-0000-0000-0000-000000000000'),
            {'new_password': 'NeuesSicheresPass123!', 'new_password_confirm': 'NeuesSicheresPass123!'},
        )
        self.assertEqual(r.status_code, 429)
