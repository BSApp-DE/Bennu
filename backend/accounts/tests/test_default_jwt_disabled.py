"""Regressionstest: der django-ninja-jwt Default-Controller darf nicht registriert sein.

Siehe Issue #106 (Security): /api/token/pair umging den MFA-Pflicht-Login komplett
und hatte kein Rate-Limiting. Der eigene AuthController (/api/auth/...) deckt den
kompletten MFA-Flow bereits ab.

Prüfung erfolgt direkt gegen den Ninja-Router (nicht über den Django-Test-Client),
da der SPA-Catch-All in urls.py nicht matchende /api/-Pfade sonst an spa_index
durchreicht (200/503 je nach Frontend-Build-Status) statt einen echten 404 zu
liefern — das würde den Test vom lokalen Build-Zustand abhängig machen.
"""
from django.test import SimpleTestCase
from django.urls import URLResolver
from django.urls.exceptions import Resolver404
from django.urls.resolvers import RegexPattern

from backend.api import api


class DefaultJWTControllerDisabledTests(SimpleTestCase):

    def setUp(self):
        patterns, _app_name, _namespace = api.urls
        self.resolver = URLResolver(RegexPattern(r'^'), patterns)

    def _assert_not_registered(self, path):
        with self.assertRaises(Resolver404):
            self.resolver.resolve(path)

    def test_token_pair_not_registered(self):
        self._assert_not_registered('token/pair')

    def test_token_refresh_not_registered(self):
        self._assert_not_registered('token/refresh')

    def test_token_verify_not_registered(self):
        self._assert_not_registered('token/verify')

    def test_custom_auth_login_still_registered(self):
        # Gegenprobe: der eigene MFA-fähige Login-Endpoint ist weiterhin vorhanden.
        match = self.resolver.resolve('auth/login')
        self.assertEqual(match.url_name, 'login')
