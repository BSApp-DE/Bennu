"""Tests für GET /api/version (Issue #53)."""
from django.test import Client, TestCase, override_settings


class VersionApiTests(TestCase):
    def setUp(self):
        self.client = Client()

    @override_settings(APP_VERSION='42', APP_BUILD_DATE='2026-09-10')
    def test_version_happy_path(self):
        response = self.client.get('/api/version')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'version': '42', 'build_date': '2026-09-10'})

    @override_settings(APP_VERSION='dev', APP_BUILD_DATE=None)
    def test_version_fallback_without_env(self):
        response = self.client.get('/api/version')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'version': 'dev', 'build_date': None})

    def test_version_no_auth_required(self):
        # Kein Authorization-Header gesetzt — Endpoint muss trotzdem 200 liefern.
        response = self.client.get('/api/version')
        self.assertEqual(response.status_code, 200)
