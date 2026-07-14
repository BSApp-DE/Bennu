"""Regressionstests: Refresh-Token-Blacklist bei Rotation und Logout (Issue #109).

Ohne aktive ninja_jwt.token_blacklist-App bleibt ein rotiertes oder per Logout
"gelöschtes" Refresh-Token bis zu 7 Tage lang wiederverwendbar, da nur das
HttpOnly-Cookie clientseitig entfernt wird. Diese Tests stellen sicher, dass
ein Token nach Rotation (token-refresh) bzw. Logout (token-logout) serverseitig
tatsächlich invalidiert ist.
"""
from django.contrib.auth import get_user_model

from tests_base import BaseAPITestCase

User = get_user_model()

LOGIN_URL = '/api/auth/login'
REFRESH_URL = '/api/auth/token-refresh'
LOGOUT_URL = '/api/auth/token-logout'


class RefreshTokenBlacklistTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        # Kein E-Mail → kein MFA → Cookie wird direkt gesetzt
        self.user = User.objects.create_user('blacklistuser', email='', password='Testpass123!')

    def _login_cookie(self):
        r = self.post_json(LOGIN_URL, {'username': 'blacklistuser', 'password': 'Testpass123!'})
        self.assertEqual(r.status_code, 200)
        return r.cookies.get('refresh_token').value

    def test_rotated_refresh_token_cannot_be_reused(self):
        old_cookie = self._login_cookie()

        self.client.cookies['refresh_token'] = old_cookie
        r = self.client.post(REFRESH_URL)
        self.assertEqual(r.status_code, 200)
        new_cookie = r.cookies.get('refresh_token').value
        self.assertNotEqual(old_cookie, new_cookie)

        # Altes (rotiertes) Token erneut verwenden -> muss abgelehnt werden
        self.client.cookies['refresh_token'] = old_cookie
        replay = self.client.post(REFRESH_URL)
        self.assertEqual(replay.status_code, 401)

        # Das neue Token funktioniert weiterhin
        self.client.cookies['refresh_token'] = new_cookie
        still_valid = self.client.post(REFRESH_URL)
        self.assertEqual(still_valid.status_code, 200)

    def test_logout_invalidates_refresh_token_serverside(self):
        cookie = self._login_cookie()

        self.client.cookies['refresh_token'] = cookie
        logout_r = self.client.post(LOGOUT_URL)
        self.assertEqual(logout_r.status_code, 204)

        # Token nach Logout erneut einsetzen (z.B. abgegriffenes Token) -> abgelehnt
        self.client.cookies['refresh_token'] = cookie
        replay = self.client.post(REFRESH_URL)
        self.assertEqual(replay.status_code, 401)

    def test_logout_with_invalid_cookie_still_204(self):
        self.client.cookies['refresh_token'] = 'not-a-real-token'
        r = self.client.post(LOGOUT_URL)
        self.assertEqual(r.status_code, 204)
