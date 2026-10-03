"""Captcha ohne Dienstleister für die Selbstregistrierung (Issue #85).

Proof-of-Work (Hashcash, SHA-256) plus Honeypot und Mindest-Ausfüllzeit. Die Aufgabe ist
zustandslos (HMAC-signiert); nur das Einlösen wird im Cache vermerkt (Replay-Schutz).
Hinweis: Proof-of-Work erhöht lediglich die Kosten für Bots — entschlossene Angreifer hält
es nicht auf. Das IP-Rate-Limit der Registrierung bleibt deshalb zusätzlich bestehen.
"""
import hashlib
import hmac
import secrets
import time

from django.conf import settings
from django.core.cache import cache
from django.utils.crypto import salted_hmac
from ninja.errors import HttpError

_FEHLER = 'Die Sicherheitsprüfung ist fehlgeschlagen. Bitte lade die Seite neu und versuche es erneut.'
_MAX_NONCE_LEN = 20


def _sign(salt: str, difficulty: int, issued_at: int, expires_at: int) -> str:
    payload = f'{salt}.{difficulty}.{issued_at}.{expires_at}'
    return salted_hmac('register-captcha', payload, algorithm='sha256').hexdigest()


def create_challenge() -> dict:
    salt = secrets.token_hex(16)
    difficulty = settings.REGISTER_CAPTCHA_DIFFICULTY
    issued_at = int(time.time())
    expires_at = issued_at + settings.REGISTER_CAPTCHA_TTL_SECONDS
    return {
        'salt': salt,
        'difficulty': difficulty,
        'issued_at': issued_at,
        'expires_at': expires_at,
        'signature': _sign(salt, difficulty, issued_at, expires_at),
    }


def _leading_zero_bits(digest: bytes) -> int:
    bits = 0
    for byte in digest:
        if byte == 0:
            bits += 8
            continue
        bits += 8 - byte.bit_length()
        break
    return bits


def verify_solution(solution, website) -> None:
    """Wirft HttpError(400) mit einheitlicher Meldung, wenn eine Prüfung fehlschlägt."""
    if website:
        raise HttpError(400, _FEHLER)
    if solution is None:
        raise HttpError(400, _FEHLER)

    expected = _sign(solution.salt, solution.difficulty, solution.issued_at, solution.expires_at)
    if not hmac.compare_digest(expected, solution.signature):
        raise HttpError(400, _FEHLER)

    now = time.time()
    if now > solution.expires_at:
        raise HttpError(400, _FEHLER)
    if now - solution.issued_at < settings.REGISTER_CAPTCHA_MIN_SECONDS:
        raise HttpError(400, _FEHLER)

    nonce = solution.nonce
    if not nonce or len(nonce) > _MAX_NONCE_LEN or not nonce.isascii() or not nonce.isdigit():
        raise HttpError(400, _FEHLER)
    digest = hashlib.sha256(f'{solution.salt}{nonce}'.encode()).digest()
    if _leading_zero_bits(digest) < solution.difficulty:
        raise HttpError(400, _FEHLER)

    # Einmal-Verwendung: add() schlägt fehl, wenn die Aufgabe bereits eingelöst wurde.
    if not cache.add(f'captcha_used:{solution.salt}', 1, timeout=settings.REGISTER_CAPTCHA_TTL_SECONDS):
        raise HttpError(400, _FEHLER)
