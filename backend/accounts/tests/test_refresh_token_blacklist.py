"""Regressionstests: Refresh-Token-Blacklist bei Rotation und Logout (Issue #109).

Ohne aktive ninja_jwt.token_blacklist-App bleibt ein rotiertes oder per Logout
"gelöschtes" Refresh-Token bis zu 7 Tage lang wiederverwendbar, da nur das
HttpOnly-Cookie clientseitig entfernt wird. Diese Tests stellen sicher, dass
ein Token nach Rotation (token-refresh) bzw. Logout (token-logout) serverseitig
tatsächlich invalidiert ist.

Seit dem Reuse-Gnadenfenster gegen die Rotating-Refresh-Navigations-Race
(harte Navigation lässt einen überlappenden zweiten Refresh-Call mit dem
gerade rotierten Alt-Token laufen, siehe `accounts/api.py::_REFRESH_GRACE_SECONDS`)
ist eine Wiederverwendung innerhalb des Fensters bewusst kein Fehler mehr —
`test_rotated_refresh_token_reuse_within_grace_window_succeeds` deckt das ab.
Erst NACH Ablauf des Fensters bleibt die harte Ablehnung bestehen
(`test_rotated_refresh_token_reuse_after_grace_window_rejected`).
"""
from django.contrib.auth import get_user_model
from django.core.cache import cache

from accounts.api import _refresh_grace_key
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

    def test_rotated_refresh_token_reuse_within_grace_window_succeeds(self):
        """Navigations-Race-Mitigation: ein überlappender zweiter Refresh-Call mit dem
        gerade rotierten Alt-Token bekommt innerhalb des Gnadenfensters dieselben, bereits
        ausgestellten neuen Tokens zurück, statt hart mit 401 abgewiesen zu werden."""
        old_cookie = self._login_cookie()

        self.client.cookies['refresh_token'] = old_cookie
        r = self.client.post(REFRESH_URL)
        self.assertEqual(r.status_code, 200)
        new_cookie = r.cookies.get('refresh_token').value
        new_access = r.json()['access']
        self.assertNotEqual(old_cookie, new_cookie)

        # Altes (rotiertes) Token innerhalb des Gnadenfensters erneut verwenden -> dieselben
        # neuen Tokens, kein 401
        self.client.cookies['refresh_token'] = old_cookie
        replay = self.client.post(REFRESH_URL)
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json()['access'], new_access)
        self.assertEqual(replay.cookies.get('refresh_token').value, new_cookie)

        # Das neue Token funktioniert unabhängig davon weiterhin
        self.client.cookies['refresh_token'] = new_cookie
        still_valid = self.client.post(REFRESH_URL)
        self.assertEqual(still_valid.status_code, 200)

    def test_rotated_refresh_token_reuse_after_grace_window_rejected(self):
        old_cookie = self._login_cookie()

        self.client.cookies['refresh_token'] = old_cookie
        r = self.client.post(REFRESH_URL)
        self.assertEqual(r.status_code, 200)

        # Gnadenfenster simuliert abgelaufen (statt real zu warten)
        cache.delete(_refresh_grace_key(old_cookie))

        self.client.cookies['refresh_token'] = old_cookie
        replay = self.client.post(REFRESH_URL)
        self.assertEqual(replay.status_code, 401)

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
