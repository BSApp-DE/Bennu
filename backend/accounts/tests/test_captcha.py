import hashlib
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import override_settings

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Verein

User = get_user_model()

CAPTCHA_URL = '/api/auth/captcha'
REGISTER_URL = '/api/auth/register'
DIFFICULTY = 8


def loese(challenge: dict) -> str:
    """Brute-force einer Nonce für niedrige Test-Schwierigkeit."""
    nonce = 0
    while True:
        digest = hashlib.sha256(f"{challenge['salt']}{nonce}".encode()).digest()
        bits = 0
        for byte in digest:
            if byte == 0:
                bits += 8
                continue
            bits += 8 - byte.bit_length()
            break
        if bits >= challenge['difficulty']:
            return str(nonce)
        nonce += 1


@override_settings(
    ALLOW_REGISTRATION=True,
    REGISTER_CAPTCHA_ENABLED=True,
    REGISTER_CAPTCHA_DIFFICULTY=DIFFICULTY,
    REGISTER_CAPTCHA_MIN_SECONDS=0,
)
class CaptchaTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        Group.objects.get_or_create(name='Sportleiter')
        self.region = self.make_region()

    def challenge(self) -> dict:
        r = self.client.get(CAPTCHA_URL)
        self.assertEqual(r.status_code, 200)
        return r.json()

    def solution(self, challenge=None, **overrides) -> dict:
        c = challenge or self.challenge()
        sol = {k: c[k] for k in ('salt', 'difficulty', 'issued_at', 'expires_at', 'signature')}
        sol['nonce'] = loese(c)
        sol.update(overrides)
        return sol

    def payload(self, captcha='auto', **overrides):
        data = {
            'username': 'captchauser',
            'email': 'captcha@test.de',
            'password': 'ValidPass123!',
            'password_confirm': 'ValidPass123!',
            'verein_name': 'TV Captcha',
            'verein_nummer': '001',
            'region_id': self.region.id,
        }
        if captcha == 'auto':
            captcha = self.solution()
        if captcha is not None:
            data['captcha'] = captcha
        data.update(overrides)
        return data

    def assert_abgelehnt(self, r):
        self.assertEqual(r.status_code, 400)
        self.assertIn('Sicherheitsprüfung', r.json()['detail'])
        self.assertFalse(User.objects.filter(username='captchauser').exists())
        self.assertFalse(Verein.objects.filter(name='TV Captcha').exists())

    def test_challenge_shape(self):
        c = self.challenge()
        self.assertTrue(c['enabled'])
        self.assertEqual(c['difficulty'], DIFFICULTY)
        self.assertEqual(len(c['signature']), 64)
        self.assertGreater(c['expires_at'], c['issued_at'])

    def test_register_with_valid_solution(self):
        r = self.post_json(REGISTER_URL, self.payload())
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(User.objects.filter(username='captchauser').exists())

    def test_missing_captcha(self):
        self.assert_abgelehnt(self.post_json(REGISTER_URL, self.payload(captcha=None)))

    def test_tampered_difficulty(self):
        c = self.challenge()
        sol = self.solution(c, difficulty=1, nonce='0')
        self.assert_abgelehnt(self.post_json(REGISTER_URL, self.payload(captcha=sol)))

    def test_tampered_salt(self):
        sol = self.solution(salt='a' * 32)
        self.assert_abgelehnt(self.post_json(REGISTER_URL, self.payload(captcha=sol)))

    def test_tampered_expires_at(self):
        c = self.challenge()
        sol = self.solution(c, expires_at=c['expires_at'] + 99999)
        self.assert_abgelehnt(self.post_json(REGISTER_URL, self.payload(captcha=sol)))

    def test_expired(self):
        sol = self.solution()
        with mock.patch('accounts.captcha.time.time', return_value=sol['expires_at'] + 1):
            r = self.post_json(REGISTER_URL, self.payload(captcha=sol))
        self.assert_abgelehnt(r)

    @override_settings(REGISTER_CAPTCHA_MIN_SECONDS=3)
    def test_too_fast(self):
        c = self.challenge()
        sol = self.solution(c)
        with mock.patch('accounts.captcha.time.time', return_value=c['issued_at'] + 1):
            r = self.post_json(REGISTER_URL, self.payload(captcha=sol))
        self.assert_abgelehnt(r)

    @override_settings(REGISTER_CAPTCHA_MIN_SECONDS=3)
    def test_after_min_seconds_ok(self):
        c = self.challenge()
        sol = self.solution(c)
        with mock.patch('accounts.captcha.time.time', return_value=c['issued_at'] + 4):
            r = self.post_json(REGISTER_URL, self.payload(captcha=sol))
        self.assertEqual(r.status_code, 200, r.content)

    def test_wrong_nonce(self):
        c = self.challenge()
        richtig = loese(c)
        falsch = next(
            str(n) for n in range(100000)
            if not hashlib.sha256(f"{c['salt']}{n}".encode()).hexdigest().startswith('00')
        )
        self.assertNotEqual(richtig, falsch)
        sol = self.solution(c, nonce=falsch)
        self.assert_abgelehnt(self.post_json(REGISTER_URL, self.payload(captcha=sol)))

    def test_nonce_not_numeric_or_too_long(self):
        c = self.challenge()
        for nonce in ('abc', '1' * 21, ''):
            sol = self.solution(c, nonce=nonce)
            self.assert_abgelehnt(self.post_json(REGISTER_URL, self.payload(captcha=sol)))

    def test_replay(self):
        sol = self.solution()
        r1 = self.post_json(REGISTER_URL, self.payload(captcha=sol))
        self.assertEqual(r1.status_code, 200, r1.content)
        r2 = self.post_json(
            REGISTER_URL,
            self.payload(captcha=sol, username='zweiter', email='zwei@test.de', verein_name='TV Zwei'),
        )
        self.assertEqual(r2.status_code, 400)
        self.assertFalse(User.objects.filter(username='zweiter').exists())
        self.assertFalse(Verein.objects.filter(name='TV Zwei').exists())

    def test_honeypot_filled(self):
        r = self.post_json(REGISTER_URL, self.payload(website='http://spam.example'))
        self.assert_abgelehnt(r)

    def test_failed_captcha_creates_nothing_and_valid_follows(self):
        self.assert_abgelehnt(self.post_json(REGISTER_URL, self.payload(captcha=None)))
        r = self.post_json(REGISTER_URL, self.payload())
        self.assertEqual(r.status_code, 200, r.content)

    @override_settings(REGISTER_CAPTCHA_ENABLED=False)
    def test_disabled_registration_works_without_captcha(self):
        r = self.post_json(REGISTER_URL, self.payload(captcha=None))
        self.assertEqual(r.status_code, 200, r.content)

    @override_settings(REGISTER_CAPTCHA_ENABLED=False)
    def test_disabled_challenge_endpoint(self):
        r = self.client.get(CAPTCHA_URL)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {'enabled': False, 'salt': '', 'difficulty': 0,
                                    'issued_at': 0, 'expires_at': 0, 'signature': ''})

    @override_settings(ALLOW_REGISTRATION=False)
    def test_registration_disabled_403(self):
        self.assertEqual(self.client.get(CAPTCHA_URL).status_code, 403)
        # 403 gewinnt vor jeder Captcha-Prüfung
        r = self.post_json(REGISTER_URL, self.payload(captcha=None))
        self.assertEqual(r.status_code, 403)

    def test_challenge_rate_limit(self):
        for _ in range(30):
            self.assertEqual(self.client.get(CAPTCHA_URL).status_code, 200)
        self.assertEqual(self.client.get(CAPTCHA_URL).status_code, 429)
