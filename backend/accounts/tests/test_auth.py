"""Tests für AuthController: Login, Refresh, Logout, Register, Me, Profile, Passwort."""

from django.contrib.auth import get_user_model
from django.test import override_settings

from tests_base import BaseAPITestCase

User = get_user_model()

LOGIN_URL = '/api/auth/login'
REFRESH_URL = '/api/auth/token-refresh'
LOGOUT_URL = '/api/auth/token-logout'
REGISTER_URL = '/api/auth/register'
ME_URL = '/api/auth/me'
PROFILE_URL = '/api/auth/profile'
CHANGE_PW_URL = '/api/auth/change-password'


class LoginTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.user = self.make_user('loginuser', 'Testpass123!')

    def test_login_valid(self):
        r = self.post_json(LOGIN_URL, {'username': 'loginuser', 'password': 'Testpass123!'})
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIn('access', data)

    def test_login_sets_refresh_cookie(self):
        # MFA ist aktiv wenn User eine E-Mail hat (mail-OTP). Ohne E-Mail → direkter Cookie.
        noemail = User.objects.create_user('noemaillogin', email='', password='Testpass123!')
        r = self.post_json(LOGIN_URL, {'username': 'noemaillogin', 'password': 'Testpass123!'})
        self.assertIn('refresh_token', r.cookies)
        noemail.delete()

    def test_login_invalid_password(self):
        r = self.post_json(LOGIN_URL, {'username': 'loginuser', 'password': 'wrongpassword'})
        self.assertEqual(r.status_code, 401)

    def test_login_unknown_user(self):
        r = self.post_json(LOGIN_URL, {'username': 'nobody', 'password': 'Testpass123!'})
        self.assertEqual(r.status_code, 401)

    def test_login_case_insensitive_username(self):
        # loginuser existiert klein — Login mit abweichender Groß-/Kleinschreibung muss trotzdem
        # funktionieren (Issue: Benutzername war bisher case-sensitiv beim Login).
        noemail = User.objects.create_user('CaseUser', email='', password='Testpass123!')
        r = self.post_json(LOGIN_URL, {'username': 'caseuser', 'password': 'Testpass123!'})
        self.assertEqual(r.status_code, 200)
        r2 = self.post_json(LOGIN_URL, {'username': 'CASEUSER', 'password': 'Testpass123!'})
        self.assertEqual(r2.status_code, 200)
        noemail.delete()

    def test_login_inactive_user(self):
        self.user.is_active = False
        self.user.save()
        r = self.post_json(LOGIN_URL, {'username': 'loginuser', 'password': 'Testpass123!'})
        self.assertEqual(r.status_code, 401)


class TokenRefreshTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        # Kein E-Mail → kein MFA → Cookie wird direkt gesetzt
        self.user = User.objects.create_user('refreshdirect', email='', password='Testpass123!')

    def _login(self):
        r = self.post_json(LOGIN_URL, {'username': 'refreshdirect', 'password': 'Testpass123!'})
        self.assertEqual(r.status_code, 200)
        return r

    def test_refresh_valid_cookie(self):
        login_r = self._login()
        cookie = login_r.cookies.get('refresh_token').value
        self.client.cookies['refresh_token'] = cookie
        r = self.client.post(REFRESH_URL)
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.json())

    def test_refresh_no_cookie(self):
        r = self.client.post(REFRESH_URL)
        self.assertEqual(r.status_code, 401)

    def test_refresh_invalid_cookie(self):
        self.client.cookies['refresh_token'] = 'invalid-token-value'
        r = self.client.post(REFRESH_URL)
        self.assertEqual(r.status_code, 401)


class LogoutTests(BaseAPITestCase):

    def test_logout_clears_cookie(self):
        # Direkter Login ohne MFA (kein E-Mail) → Cookie vorhanden, dann Logout
        User.objects.create_user('logoutdirect', email='', password='Testpass123!')
        login_r = self.post_json(LOGIN_URL, {'username': 'logoutdirect', 'password': 'Testpass123!'})
        cookie = login_r.cookies.get('refresh_token').value
        self.client.cookies['refresh_token'] = cookie
        r = self.client.post(LOGOUT_URL)
        self.assertEqual(r.status_code, 204)

    def test_logout_without_cookie_still_204(self):
        r = self.client.post(LOGOUT_URL)
        self.assertEqual(r.status_code, 204)


@override_settings(ALLOW_REGISTRATION=True)
@override_settings(REGISTER_CAPTCHA_ENABLED=False)
class RegisterTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        # Issue #79 — Registrierung legt den Verein des Sportleiters mit an.
        self.region = self.make_region()
        self.verein_felder = {
            'verein_name': 'TV Neu',
            'verein_nummer': '001',
            'region_id': self.region.id,
        }

    def test_register_success(self):
        r = self.post_json(REGISTER_URL, {
            'username': 'newuser',
            'email': 'new@test.de',
            'password': 'ValidPass123!',
            'password_confirm': 'ValidPass123!',
            **self.verein_felder,
        })
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['username'], 'newuser')
        self.assertFalse(data['is_staff'])

    def test_register_duplicate_username(self):
        self.make_user('existing', 'Testpass123!')
        r = self.post_json(REGISTER_URL, {
            'username': 'existing',
            'email': 'other@test.de',
            'password': 'ValidPass123!',
            'password_confirm': 'ValidPass123!',
            **self.verein_felder,
        })
        self.assertEqual(r.status_code, 400)

    def test_register_duplicate_username_case_insensitive(self):
        # "existing" ist vergeben — "Existing" muss trotz anderer Groß-/Kleinschreibung
        # als Duplikat gelten (case-insensitive Uniqueness).
        self.make_user('existing', 'Testpass123!')
        r = self.post_json(REGISTER_URL, {
            'username': 'Existing',
            'email': 'other@test.de',
            'password': 'ValidPass123!',
            'password_confirm': 'ValidPass123!',
            **self.verein_felder,
        })
        self.assertEqual(r.status_code, 400)

    def test_register_username_mit_leerzeichen_abgelehnt(self):
        r = self.post_json(REGISTER_URL, {
            'username': 'user name',
            'email': 'spacey@test.de',
            'password': 'ValidPass123!',
            'password_confirm': 'ValidPass123!',
            **self.verein_felder,
        })
        self.assertEqual(r.status_code, 422)
        self.assertFalse(User.objects.filter(username='user name').exists())

    def test_register_duplicate_email(self):
        self.make_user('user1', 'Testpass123!', email='same@test.de')
        r = self.post_json(REGISTER_URL, {
            'username': 'user2',
            'email': 'same@test.de',
            'password': 'ValidPass123!',
            'password_confirm': 'ValidPass123!',
            **self.verein_felder,
        })
        self.assertEqual(r.status_code, 400)

    def test_register_weak_password(self):
        r = self.post_json(REGISTER_URL, {
            'username': 'weakuser',
            'email': 'weak@test.de',
            'password': '123',
            'password_confirm': '123',
            **self.verein_felder,
        })
        self.assertEqual(r.status_code, 400)

    def test_register_passwords_mismatch(self):
        r = self.post_json(REGISTER_URL, {
            'username': 'mismatch',
            'email': 'mismatch@test.de',
            'password': 'ValidPass123!',
            'password_confirm': 'OtherPass456!',
            **self.verein_felder,
        })
        self.assertIn(r.status_code, [400, 422])

    @override_settings(ALLOW_REGISTRATION=False)
    def test_register_disabled(self):
        r = self.post_json(REGISTER_URL, {
            'username': 'blocked',
            'email': 'blocked@test.de',
            'password': 'ValidPass123!',
            'password_confirm': 'ValidPass123!',
            **self.verein_felder,
        })
        self.assertEqual(r.status_code, 403)


class MeTests(BaseAPITestCase):

    def test_me_authenticated(self):
        user = self.make_user('meuser', 'Testpass123!', email='me@test.de')
        r = self.get(ME_URL, user=user)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['username'], 'meuser')
        self.assertEqual(data['email'], 'me@test.de')
        self.assertFalse(data['is_staff'])
        self.assertIsInstance(data['groups'], list)
        self.assertIsInstance(data['permissions'], list)

    def test_me_unauthenticated(self):
        r = self.get(ME_URL)
        self.assertEqual(r.status_code, 401)

    def test_me_staff_flag(self):
        staff = self.make_staff('mystaff')
        r = self.get(ME_URL, user=staff)
        self.assertTrue(r.json()['is_staff'])


class ProfileTests(BaseAPITestCase):

    def test_update_email(self):
        user = self.make_user('profuser', 'Testpass123!', email='old@test.de')
        r = self.patch_json(
            PROFILE_URL, {'email': 'new@test.de', 'current_password': 'Testpass123!'}, user=user,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['email'], 'new@test.de')
        user.refresh_from_db()
        self.assertEqual(user.email, 'new@test.de')

    def test_update_email_without_password_rejected(self):
        # Issue #29 — E-Mail-Änderung ist sicherheitsrelevant (Ziel von Mail-OTP-MFA und
        # Passwort-Reset), verlangt daher Passwort-Bestätigung analog change-password.
        user = self.make_user('profuser4', 'Testpass123!', email='old4@test.de')
        r = self.patch_json(PROFILE_URL, {'email': 'new4@test.de'}, user=user)
        self.assertEqual(r.status_code, 400)
        user.refresh_from_db()
        self.assertEqual(user.email, 'old4@test.de')

    def test_update_email_wrong_password_rejected(self):
        user = self.make_user('profuser5', 'Testpass123!', email='old5@test.de')
        r = self.patch_json(
            PROFILE_URL, {'email': 'new5@test.de', 'current_password': 'falsches-passwort'}, user=user,
        )
        self.assertEqual(r.status_code, 400)
        user.refresh_from_db()
        self.assertEqual(user.email, 'old5@test.de')

    def test_update_email_duplicate_rejected(self):
        self.make_user('other', 'Testpass123!', email='taken@test.de')
        user = self.make_user('profuser2', 'Testpass123!', email='myemail@test.de')
        r = self.patch_json(
            PROFILE_URL, {'email': 'taken@test.de', 'current_password': 'Testpass123!'}, user=user,
        )
        self.assertEqual(r.status_code, 400)

    def test_update_email_same_user_ok(self):
        user = self.make_user('profuser3', 'Testpass123!', email='same@test.de')
        r = self.patch_json(PROFILE_URL, {'email': 'same@test.de'}, user=user)
        self.assertEqual(r.status_code, 200)

    def test_profile_unauthenticated(self):
        r = self.patch_json(PROFILE_URL, {'email': 'x@x.de'})
        self.assertEqual(r.status_code, 401)


class ChangePasswordTests(BaseAPITestCase):

    def test_change_password_success(self):
        user = self.make_user('pwuser', 'OldPass123!')
        r = self.post_json(CHANGE_PW_URL, {
            'current_password': 'OldPass123!',
            'new_password': 'NewPass456!',
            'new_password_confirm': 'NewPass456!',
        }, user=user)
        self.assertEqual(r.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password('NewPass456!'))

    def test_change_password_wrong_current(self):
        user = self.make_user('pwuser2', 'OldPass123!')
        r = self.post_json(CHANGE_PW_URL, {
            'current_password': 'WrongOld!',
            'new_password': 'NewPass456!',
            'new_password_confirm': 'NewPass456!',
        }, user=user)
        self.assertEqual(r.status_code, 400)

    def test_change_password_weak_new(self):
        user = self.make_user('pwuser3', 'OldPass123!')
        r = self.post_json(CHANGE_PW_URL, {
            'current_password': 'OldPass123!',
            'new_password': '123',
            'new_password_confirm': '123',
        }, user=user)
        self.assertEqual(r.status_code, 400)

    def test_change_password_mismatch(self):
        user = self.make_user('pwuser4', 'OldPass123!')
        r = self.post_json(CHANGE_PW_URL, {
            'current_password': 'OldPass123!',
            'new_password': 'NewPass456!',
            'new_password_confirm': 'DifferentPass!',
        }, user=user)
        self.assertIn(r.status_code, [400, 422])

    def test_change_password_unauthenticated(self):
        r = self.post_json(CHANGE_PW_URL, {
            'current_password': 'x',
            'new_password': 'y',
            'new_password_confirm': 'y',
        })
        self.assertEqual(r.status_code, 401)
