from django.conf import settings
from django.test import SimpleTestCase


class PublicCacheAliasTests(SimpleTestCase):
    def test_public_alias_is_configured(self):
        self.assertIn('public', settings.CACHES)
        self.assertIn('ratelimit', settings.CACHES)

    def test_public_computations_do_not_use_default_cache(self):
        """Öffentliche Berechnungen dürfen nur den Alias `public` nutzen, nie den default-Cache
        (MFA-Tokens, Brute-Force-Zähler)."""
        import inspect

        from wettkampf import public_api

        src = inspect.getsource(public_api)
        self.assertNotIn('from django.core.cache import cache\n', src)
        self.assertIn("caches['public']", src)
