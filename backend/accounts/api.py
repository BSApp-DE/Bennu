import hashlib
import logging
import random
import secrets

import pyotp
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpResponse
from ninja import Schema
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from ninja_jwt.authentication import JWTAuth
from ninja_jwt.tokens import RefreshToken, TokenError

from backend.request_utils import get_client_ip as _get_client_ip
from benachrichtigungen.delivery import has_telegram_link, send_login_code
from nachrichten.models import Benachrichtigungseinstellung
from . import captcha
from .models import AktiveRolle, PasswortResetToken, UserTOTP
from .auth import effektiver_user, rolle_aus_request
from .rollen import ROLLEN_LABELS, STANDARD_GRUPPEN, ermittle_letzte_rolle, verfuegbare_rollen
from .schemas import (
    CaptchaChallengeSchema, ChangePasswordSchema, EinladungRegisterSchema, PasswortResetSchema, PasswortVergessenSchema, RegisterSchema,
    AktiveRolleSchema, RollenResponseSchema, UpdateProfileSchema, UserSchema,
)

User = get_user_model()
logger = logging.getLogger(__name__)


def _kanaele_out(einstellung) -> list[str]:
    return [k for k, an in (('MAIL', einstellung.kanal_mail), ('TELEGRAM', einstellung.kanal_telegram)) if an]


def _user_out(user, rolle: str | None = None) -> dict:
    """`rolle` (Issue #112): aktive Rolle aus `X-Active-Role` — dann spiegeln `is_staff`,
    `permissions` und `groups` nur diese Rolle wider; `roles`/`last_role` bleiben die des
    echten Users (sonst könnte der Rollenwechsel sich selbst aussperren)."""
    einstellung, _ = Benachrichtigungseinstellung.objects.get_or_create(user=user)
    gruppen = list(user.groups.values_list('name', flat=True))
    sicht = user
    if rolle:
        sicht = effektiver_user(user, rolle)
        # Standardrollen-Gruppen nur für die aktive Rolle; eigene Gruppen bleiben.
        fremde = set(STANDARD_GRUPPEN.values()) - {STANDARD_GRUPPEN[rolle]}
        gruppen = [g for g in gruppen if g not in fremde]
        if STANDARD_GRUPPEN[rolle] not in gruppen:
            gruppen.append(STANDARD_GRUPPEN[rolle])
    return {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'is_staff': sicht.is_staff,
        'groups': gruppen,
        'permissions': sorted(sicht.get_all_permissions()),
        'notification_interval': einstellung.intervall,
        'only_new_messages': einstellung.nur_neue_nachrichten,
        'notification_channels': _kanaele_out(einstellung),
        'mfa_channel': einstellung.mfa_kanal,
        'roles': verfuegbare_rollen(user),
        'last_role': ermittle_letzte_rolle(user),
    }


# ── Rate-Limiting Helpers ─────────────────────────────────────────────────────

_LOGIN_RATE_LIMIT = 10
_LOGIN_RATE_WINDOW = 900  # 15 Minuten

_MFA_VERIFY_LIMIT = 5
_MFA_RESEND_LIMIT = 3

_REGISTER_RATE_LIMIT = 5
_REGISTER_RATE_WINDOW = 3600  # 1 Stunde


def _check_login_rate_limit(request) -> None:
    if cache.get(f'login_fail:{_get_client_ip(request)}', 0) >= _LOGIN_RATE_LIMIT:
        raise HttpError(429, 'Zu viele Anmeldeversuche. Bitte in 15 Minuten erneut versuchen.')


def _record_login_failure(request) -> None:
    key = f'login_fail:{_get_client_ip(request)}'
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=_LOGIN_RATE_WINDOW)


def _check_mfa_verify_limit(mfa_token: str) -> None:
    if cache.get(f'mfa_verify_fail:{mfa_token}', 0) >= _MFA_VERIFY_LIMIT:
        cache.delete(_mfa_pending_key(mfa_token))
        raise HttpError(429, 'Zu viele Versuche. Bitte erneut anmelden.')


def _record_mfa_verify_failure(mfa_token: str) -> None:
    key = f'mfa_verify_fail:{mfa_token}'
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=_MFA_TTL)


def _reset_mfa_verify_failures(mfa_token: str) -> None:
    cache.delete(f'mfa_verify_fail:{mfa_token}')


def _check_mfa_resend_limit(mfa_token: str) -> None:
    if cache.get(f'mfa_resend:{mfa_token}', 0) >= _MFA_RESEND_LIMIT:
        raise HttpError(429, 'Zu viele Resend-Anfragen. Bitte später erneut versuchen.')


def _record_mfa_resend(mfa_token: str) -> None:
    key = f'mfa_resend:{mfa_token}'
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=_MFA_TTL)


_MFA_DEBUG_RATE_LIMIT = 10
_MFA_DEBUG_RATE_WINDOW = 900  # 15 Minuten


def _check_mfa_debug_rate_limit(request) -> None:
    if cache.get(f'mfa_debug:{_get_client_ip(request)}', 0) >= _MFA_DEBUG_RATE_LIMIT:
        raise HttpError(429, 'Zu viele Versuche. Bitte später erneut versuchen.')


def _record_mfa_debug_attempt(request) -> None:
    key = f'mfa_debug:{_get_client_ip(request)}'
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=_MFA_DEBUG_RATE_WINDOW)


def _check_register_rate_limit(request) -> None:
    if cache.get(f'register:{_get_client_ip(request)}', 0) >= _REGISTER_RATE_LIMIT:
        raise HttpError(429, 'Zu viele Registrierungsversuche. Bitte später erneut versuchen.')


def _record_register(request) -> None:
    key = f'register:{_get_client_ip(request)}'
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=_REGISTER_RATE_WINDOW)


_CAPTCHA_RATE_LIMIT = 30
_CAPTCHA_RATE_WINDOW = 600  # 10 Minuten


def _check_captcha_rate_limit(request) -> None:
    if cache.get(f'captcha_issue:{_get_client_ip(request)}', 0) >= _CAPTCHA_RATE_LIMIT:
        raise HttpError(429, 'Zu viele Anfragen. Bitte später erneut versuchen.')


def _record_captcha_issue(request) -> None:
    key = f'captcha_issue:{_get_client_ip(request)}'
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=_CAPTCHA_RATE_WINDOW)


_PASSWORT_VERGESSEN_LIMIT = 5
_PASSWORT_VERGESSEN_WINDOW = 3600  # 1 Stunde


def _check_passwort_vergessen_rate_limit(request) -> None:
    if cache.get(f'passwort_vergessen:{_get_client_ip(request)}', 0) >= _PASSWORT_VERGESSEN_LIMIT:
        raise HttpError(429, 'Zu viele Anfragen. Bitte später erneut versuchen.')


def _record_passwort_vergessen(request) -> None:
    key = f'passwort_vergessen:{_get_client_ip(request)}'
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=_PASSWORT_VERGESSEN_WINDOW)


_PASSWORT_RESET_LIMIT = 10
_PASSWORT_RESET_WINDOW = 900  # 15 Minuten


def _check_passwort_reset_rate_limit(request) -> None:
    """Issue #152 — Defense-in-Depth: UUID4-Tokens sind praktisch nicht brute-forcebar, aber
    Validierung + Durchführung teilen sich denselben IP-Zähler, da beide zum selben
    Angriffsvektor (Token-Erraten/-Ausprobieren) gehören."""
    if cache.get(f'passwort_reset:{_get_client_ip(request)}', 0) >= _PASSWORT_RESET_LIMIT:
        raise HttpError(429, 'Zu viele Versuche. Bitte später erneut versuchen.')


def _record_passwort_reset(request) -> None:
    key = f'passwort_reset:{_get_client_ip(request)}'
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=_PASSWORT_RESET_WINDOW)


# ── MFA Helpers ───────────────────────────────────────────────────────────────

_MFA_TTL = 300  # 5 Minuten


def _mfa_pending_key(token: str) -> str:
    return f'mfa_pending:{token}'


def _mfa_mail_key(user_id: int) -> str:
    return f'mfa_mail:{user_id}'


def _store_mfa_pending(user_id: int, method: str) -> str:
    token = secrets.token_urlsafe(32)
    cache.set(_mfa_pending_key(token), {'user_id': user_id, 'method': method}, timeout=_MFA_TTL)
    return token


def _set_mfa_pending_method(token: str, method: str) -> None:
    pending = cache.get(_mfa_pending_key(token))
    if pending:
        pending['method'] = method
        cache.set(_mfa_pending_key(token), pending, timeout=_MFA_TTL)


def _get_mfa_pending(token: str) -> dict | None:
    return cache.get(_mfa_pending_key(token))


def _send_mail_otp(user, mfa_token: str, code: str | None = None) -> None:
    from backend.mail_utils import send_branded_mail

    code = code or f'{secrets.randbelow(1_000_000):06d}'
    cache.set(_mfa_mail_key(user.id), {'code': code, 'mfa_token': mfa_token}, timeout=_MFA_TTL)
    # Zeitkritisch (Nutzer wartet aktiv im Login-Flow) — direkter, ungedrosselter Versand,
    # kein Huey-Queueing (siehe mail_utils.py-Modul-Docstring).
    send_branded_mail(
        subject='Dein BSApp - Bennu Anmeldecode',
        template_name='emails/mfa_otp.html',
        context={'username': user.username, 'code': code},
        recipient_list=[user.email],
    )


def _send_mfa_code(user, mfa_token: str, channel: str) -> str:
    """Sendet den Login-Code über den gewünschten Kanal und liefert den tatsächlich genutzten
    ('mail' | 'telegram'). Telegram fällt bei jedem Fehler auf E-Mail zurück (Issue #215), damit
    sich niemand aussperrt; hat der Benutzer keine E-Mail, bleibt es bei Telegram-Fehler → mail
    (der Versand schlägt dann wie bisher laut fehl)."""
    if channel == 'TELEGRAM':
        code = f'{secrets.randbelow(1_000_000):06d}'
        if send_login_code(user, code, _MFA_TTL // 60):
            cache.set(_mfa_mail_key(user.id), {'code': code, 'mfa_token': mfa_token}, timeout=_MFA_TTL)
            return 'telegram'
    _send_mail_otp(user, mfa_token)
    return 'mail'


# ── Schemas ───────────────────────────────────────────────────────────────────

class LoginResponse(Schema):
    access: str | None = None
    mfa_required: bool = False
    mfa_token: str | None = None
    method: str | None = None  # 'totp' | 'mail' | 'telegram'


class MFAVerifySchema(Schema):
    mfa_token: str
    code: str


class MFAResendSchema(Schema):
    mfa_token: str
    channel: str | None = None  # 'MAIL' erzwingt den E-Mail-Fallback (Issue #215)


class DebugCodeResponse(Schema):
    code: str | None = None


class TOTPStatusResponse(Schema):
    is_active: bool


class TOTPSetupResponse(Schema):
    secret: str
    provisioning_uri: str
    qr_b64: str


class TOTPConfirmSchema(Schema):
    code: str


class TOTPDeleteSchema(Schema):
    current_password: str


_REFRESH_COOKIE = 'refresh_token'
_COOKIE_PATH = '/api/auth/'
_COOKIE_MAX_AGE = 7 * 24 * 3600  # 7 Tage


def _cookie_kwargs(request) -> dict:
    return {
        'httponly': True,
        'secure': not settings.DEBUG,
        'samesite': 'Lax',
        'max_age': _COOKIE_MAX_AGE,
        'path': _COOKIE_PATH,
    }


# Kurzes Wiederverwendungsfenster gegen die Rotating-Refresh-Token-Race bei harten
# Navigationen (page.goto()/Linkklick startet eine neue Seite, während der alten Seite
# eigener Refresh-Call noch unterwegs ist — die neue Seite sendet dann u.U. den durch den
# ersten Call bereits rotierten/geblacklisteten Cookie-Wert). Ohne Gnadenfenster würde der
# zweite Call hart mit 401 abgelehnt und der Cookie gelöscht, obwohl die Session gültig ist.
# 10s deckt die realistische Race-Fensterbreite komfortabel ab, hält das Wiederverwendungs-
# Fenster für einen gestohlenen Alt-Token aber eng begrenzt (Standard-Mitigation bei
# Rotating Refresh Tokens, z.B. Auth0 "Reuse Interval").
_REFRESH_GRACE_SECONDS = 10


def _refresh_grace_key(token_str: str) -> str:
    return f'refresh_grace:{hashlib.sha256(token_str.encode()).hexdigest()}'


class LoginSchema(Schema):
    username: str
    password: str


class AccessTokenResponse(Schema):
    access: str


class PasswortResetValidResponse(Schema):
    valid: bool


@api_controller('/auth', tags=['Auth'])
class AuthController:

    @route.post('/login', response=LoginResponse, auth=None)
    def login(self, request, data: LoginSchema, response: HttpResponse):
        _check_login_rate_limit(request)
        # Login case-insensitiv: eingegebenen Namen auf die tatsächlich gespeicherte
        # Schreibweise auflösen, bevor authenticate() den exakten Vergleich macht.
        # Kein Treffer → Original-Eingabe durchreichen, authenticate() liefert dann
        # regulär None (inkl. Djangos eingebautem Dummy-Hasher-Timing-Schutz).
        resolved_username = (
            User.objects.filter(username__iexact=data.username)
            .values_list('username', flat=True)
            .first()
            or data.username
        )
        user = authenticate(request, username=resolved_username, password=data.password)
        if user is None or not user.is_active:
            _record_login_failure(request)
            raise HttpError(401, 'Ungültige Anmeldedaten')
        cache.delete(f'login_fail:{_get_client_ip(request)}')

        # TOTP aktiv?
        try:
            totp_obj = user.totp
            has_totp = totp_obj.is_active
        except UserTOTP.DoesNotExist:
            has_totp = False

        if has_totp:
            mfa_token = _store_mfa_pending(user.id, 'totp')
            return LoginResponse(mfa_required=True, mfa_token=mfa_token, method='totp')

        if user.email:
            einstellung, _ = Benachrichtigungseinstellung.objects.get_or_create(user=user)
            mfa_token = _store_mfa_pending(user.id, 'mail')
            method = _send_mfa_code(user, mfa_token, einstellung.mfa_kanal)
            _set_mfa_pending_method(mfa_token, method)
            return LoginResponse(mfa_required=True, mfa_token=mfa_token, method=method)

        # Kein MFA möglich → direkt einloggen
        refresh = RefreshToken.for_user(user)
        response.set_cookie(_REFRESH_COOKIE, str(refresh), **_cookie_kwargs(request))
        return LoginResponse(access=str(refresh.access_token))

    @route.post('/mfa/verify', response=AccessTokenResponse, auth=None)
    def mfa_verify(self, request, data: MFAVerifySchema, response: HttpResponse):
        _check_mfa_verify_limit(data.mfa_token)
        pending = _get_mfa_pending(data.mfa_token)
        if not pending:
            raise HttpError(400, 'Code abgelaufen oder ungültig. Bitte erneut anmelden.')
        try:
            user = User.objects.get(pk=pending['user_id'])
        except User.DoesNotExist:
            raise HttpError(400, 'Ungültige Sitzung')

        if pending['method'] == 'totp':
            try:
                totp = pyotp.TOTP(user.totp.secret)
            except UserTOTP.DoesNotExist:
                raise HttpError(400, 'TOTP nicht konfiguriert')
            if not totp.verify(data.code, valid_window=1):
                _record_mfa_verify_failure(data.mfa_token)
                raise HttpError(401, 'Ungültiger Code')
        else:
            mail_data = cache.get(_mfa_mail_key(user.id))
            if not mail_data or mail_data.get('mfa_token') != data.mfa_token:
                raise HttpError(400, 'Code abgelaufen')
            if mail_data['code'] != data.code.strip():
                _record_mfa_verify_failure(data.mfa_token)
                raise HttpError(401, 'Ungültiger Code')
            cache.delete(_mfa_mail_key(user.id))

        cache.delete(_mfa_pending_key(data.mfa_token))
        refresh = RefreshToken.for_user(user)
        response.set_cookie(_REFRESH_COOKIE, str(refresh), **_cookie_kwargs(request))
        return {'access': str(refresh.access_token)}

    @route.post('/mfa/resend', response={204: None}, auth=None)
    def mfa_resend(self, request, data: MFAResendSchema):
        pending = _get_mfa_pending(data.mfa_token)
        if not pending or pending['method'] not in ('mail', 'telegram'):
            raise HttpError(400, 'Ungültige Anfrage')
        _check_mfa_resend_limit(data.mfa_token)
        try:
            user = User.objects.get(pk=pending['user_id'])
        except User.DoesNotExist:
            raise HttpError(400, 'Ungültige Sitzung')
        # Fallback (Issue #215): wer Telegram verloren hat, kann den Code per E-Mail anfordern.
        # Der Login-Zustand (Passwort bereits geprüft) und die Resend-Limits bleiben gleich.
        wanted = 'MAIL' if data.channel == 'MAIL' else pending['method'].upper()
        if not user.email:
            wanted = 'TELEGRAM'
        method = _send_mfa_code(user, data.mfa_token, wanted)
        _set_mfa_pending_method(data.mfa_token, method)
        _record_mfa_resend(data.mfa_token)
        return 204, None

    @route.get('/mfa/debug-code', response=DebugCodeResponse, auth=None)
    def mfa_debug_code(self, request, username: str):
        """Nur für Playwright-E2E-Tests (Issue #1) — liefert den aktuell gültigen MFA-Code für
        einen Test-User, damit der Login-Flow ohne echten Authenticator/Mail-Postfach
        durchgespielt werden kann. Exakt wie `seed_e2e_user.py` hart auf DEBUG=True gegatet:
        in Produktion (DEBUG=False) 404, kein MFA-Bypass außerhalb von Test-Umgebungen.
        TOTP-Code wird live via `pyotp` aus dem Secret berechnet (kein Cache-Zustand nötig),
        Mail-OTP-Code kommt aus dem ohnehin bestehenden `_mfa_mail_key`-Cache-Eintrag.

        Zusätzlich hart auf `e2e_`-Präfix gegatet + Rate-Limit (Issue #19): ohne diese
        Einschränkung wäre der Endpoint in DEBUG-Umgebungen mit produktionsnahen Daten
        (Staging mit echten Usern) ein unauthentifiziertes MFA-Bypass-Oracle für beliebige
        Accounts. Alle echten E2E-Test-User heißen `e2e_*` (siehe seed_e2e_user.py), daher
        bleibt der Endpoint für seinen eigentlichen Zweck voll funktionsfähig.
        """
        if not settings.DEBUG or not username.startswith('e2e_'):
            raise HttpError(404, 'Not Found')
        _check_mfa_debug_rate_limit(request)
        _record_mfa_debug_attempt(request)
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            raise HttpError(404, 'User nicht gefunden')
        try:
            if user.totp.is_active:
                return {'code': pyotp.TOTP(user.totp.secret).now()}
        except UserTOTP.DoesNotExist:
            pass
        mail_data = cache.get(_mfa_mail_key(user.id))
        return {'code': mail_data['code'] if mail_data else None}

    @route.get('/mfa/totp', response=TOTPStatusResponse, auth=JWTAuth())
    def totp_status(self, request):
        try:
            is_active = request.user.totp.is_active
        except UserTOTP.DoesNotExist:
            is_active = False
        return {'is_active': is_active}

    @route.post('/mfa/totp/setup', response=TOTPSetupResponse, auth=JWTAuth())
    def totp_setup(self, request):
        import base64, io
        import qrcode.image.pil

        # Issue #30 — Setup darf ein aktives TOTP nicht stillschweigend überschreiben (deaktiviert
        # sonst MFA + gibt dem Aufrufer ein neues Secret, mit dem er den zweiten Faktor
        # übernehmen könnte). Erst nach explizitem Deaktivieren (DELETE) wieder möglich.
        try:
            if request.user.totp.is_active:
                raise HttpError(409, 'TOTP ist bereits aktiv — zuerst deaktivieren')
        except UserTOTP.DoesNotExist:
            pass

        secret = pyotp.random_base32()
        totp = pyotp.TOTP(secret)
        uri = totp.provisioning_uri(
            name=request.user.email or request.user.username,
            issuer_name='BSApp - Bennu',
        )
        # QR-Code als base64 PNG
        img = qrcode.make(uri, image_factory=qrcode.image.pil.PilImage)
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        qr_b64 = f'data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}'

        # Provisorisch speichern (noch nicht aktiv)
        totp_obj, _ = UserTOTP.objects.get_or_create(user=request.user)
        totp_obj.secret = secret
        totp_obj.is_active = False
        totp_obj.save()

        return {'secret': secret, 'provisioning_uri': uri, 'qr_b64': qr_b64}

    @route.post('/mfa/totp/confirm', response={204: None}, auth=JWTAuth())
    def totp_confirm(self, request, data: TOTPConfirmSchema):
        try:
            totp_obj = request.user.totp
        except UserTOTP.DoesNotExist:
            raise HttpError(400, 'Zuerst Setup starten')
        if totp_obj.is_active:
            raise HttpError(400, 'TOTP bereits aktiv')
        totp = pyotp.TOTP(totp_obj.secret)
        if not totp.verify(data.code, valid_window=1):
            raise HttpError(400, 'Ungültiger Code — bitte erneut versuchen')
        totp_obj.is_active = True
        totp_obj.save()
        return 204, None

    @route.delete('/mfa/totp', response={204: None}, auth=JWTAuth())
    def totp_delete(self, request, data: TOTPDeleteSchema):
        # Issue #30 — Passwort-Bestätigung analog change-password: ein gestohlener/
        # abgefangener Access-Token allein darf MFA nicht dauerhaft entfernen können.
        if not request.user.check_password(data.current_password):
            raise HttpError(400, 'Current password is incorrect')
        try:
            request.user.totp.delete()
        except UserTOTP.DoesNotExist:
            pass
        return 204, None

    @route.post('/token-refresh', response=AccessTokenResponse, auth=None)
    def token_refresh(self, request, response: HttpResponse):
        token_str = request.COOKIES.get(_REFRESH_COOKIE)
        if not token_str:
            raise HttpError(401, 'Kein Refresh-Token vorhanden')
        try:
            old_refresh = RefreshToken(token_str)
            user = User.objects.get(pk=old_refresh['user_id'])
        except (TokenError, User.DoesNotExist):
            # Gnadenfenster (siehe _REFRESH_GRACE_SECONDS): dieser Token wurde ggf. erst vor
            # Kurzem durch einen anderen, überlappenden Refresh-Call bereits rotiert — dann
            # dieselben frisch ausgestellten Tokens erneut ausliefern statt hart abzulehnen.
            grace = cache.get(_refresh_grace_key(token_str))
            if grace is not None:
                response.set_cookie(_REFRESH_COOKIE, grace['refresh'], **_cookie_kwargs(request))
                return {'access': grace['access']}
            response.delete_cookie(_REFRESH_COOKIE, path=_COOKIE_PATH)
            raise HttpError(401, 'Refresh-Token ungültig oder abgelaufen')
        old_refresh.blacklist()
        new_refresh = RefreshToken.for_user(user)
        new_access_str = str(new_refresh.access_token)
        new_refresh_str = str(new_refresh)
        cache.set(
            _refresh_grace_key(token_str),
            {'access': new_access_str, 'refresh': new_refresh_str},
            timeout=_REFRESH_GRACE_SECONDS,
        )
        response.set_cookie(_REFRESH_COOKIE, new_refresh_str, **_cookie_kwargs(request))
        return {'access': new_access_str}

    @route.post('/token-logout', response={204: None}, auth=None)
    def token_logout(self, request, response: HttpResponse):
        token_str = request.COOKIES.get(_REFRESH_COOKIE)
        if token_str:
            try:
                RefreshToken(token_str).blacklist()
            except TokenError:
                pass
        response.delete_cookie(_REFRESH_COOKIE, path=_COOKIE_PATH)
        return 204, None

    @route.get('/captcha', response=CaptchaChallengeSchema, auth=None)
    def get_captcha(self, request):
        if not getattr(settings, 'ALLOW_REGISTRATION', True):
            raise HttpError(403, 'Registration is disabled')
        _check_captcha_rate_limit(request)
        _record_captcha_issue(request)
        if not settings.REGISTER_CAPTCHA_ENABLED:
            return {'enabled': False}
        return {'enabled': True, **captcha.create_challenge()}

    @route.post('/register', response=UserSchema, auth=None)
    def register(self, request, data: RegisterSchema):
        if not getattr(settings, 'ALLOW_REGISTRATION', True):
            raise HttpError(403, 'Registration is disabled')

        _check_register_rate_limit(request)

        if settings.REGISTER_CAPTCHA_ENABLED:
            captcha.verify_solution(data.captcha, data.website)

        # Case-insensitiv prüfen — "Gero" und "gero" gelten als derselbe Benutzername
        # (Original-Schreibweise bleibt beim Speichern trotzdem erhalten).
        if User.objects.filter(username__iexact=data.username).exists():
            raise HttpError(400, 'Username already taken')

        if User.objects.filter(email=data.email).exists():
            raise HttpError(400, 'Email already in use')

        try:
            validate_password(data.password)
        except DjangoValidationError as e:
            raise HttpError(400, ' '.join(e.messages))

        # Issue #79 — Verein wird mit angelegt: erst alle Prüfungen, dann alles atomar anlegen.
        from django.contrib.auth.models import Group
        from django.db import transaction

        from vereinsverwaltung.models import Region, Verein

        try:
            region = Region.objects.get(pk=data.region_id)
        except Region.DoesNotExist:
            raise HttpError(404, 'Region nicht gefunden.')
        if Region.objects.filter(region_uebergeordnet=region).exists():
            raise HttpError(
                400, 'Bitte wähle die unterste Region Deines Vereins (diese Region hat Unterregionen).'
            )
        identifier = region.get_volles_kuerzel() + data.club_number
        if len(identifier) > 20:
            raise HttpError(
                400, f'Die Vereinsnummer ist zu lang (Kennung max. 20 Zeichen, hier {len(identifier)}).'
            )
        if Verein.objects.filter(identifier=identifier).exists():
            raise HttpError(409, f'Die Vereinskennung „{identifier}“ ist bereits vergeben.')
        if Verein.objects.filter(region=region, name__iexact=data.club_name).exists():
            raise HttpError(
                409,
                'Ein Verein mit diesem Namen existiert in dieser Region bereits. Die Zuordnung zu '
                'einem bestehenden Verein erfolgt per Einladung durch dessen Sportleiter.',
            )

        with transaction.atomic():
            user = User.objects.create_user(
                username=data.username,
                email=data.email,
                password=data.password,
            )
            verein = Verein.objects.create(name=data.club_name, identifier=identifier, region=region)
            verein.mitarbeiter.add(user)
            try:
                user.groups.add(Group.objects.get(name='Sportleiter'))
            except Group.DoesNotExist:
                pass
        _record_register(request)

        # Best effort — ein Fehler bei der Benachrichtigung darf die Registrierung nicht scheitern lassen.
        try:
            from nachrichten.utils import benachrichtige_ligaleiter_neuer_verein
            benachrichtige_ligaleiter_neuer_verein(verein, user)
        except Exception:
            logger.exception('Ligaleiter-Benachrichtigung für neuen Verein %s fehlgeschlagen', verein.id)

        return {'id': user.id, 'username': user.username, 'email': user.email,
                'is_staff': user.is_staff, 'groups': list(user.groups.values_list('name', flat=True)),
                'permissions': []}

    @route.post('/passwort-vergessen', response={204: None}, auth=None)
    def passwort_vergessen(self, request, data: PasswortVergessenSchema):
        from backend.mail_utils import send_branded_mail_rate_limited

        _check_passwort_vergessen_rate_limit(request)
        _record_passwort_vergessen(request)

        # Enumeration-Schutz (Issue #121): unabhängig vom Ergebnis (E-Mail unbekannt, Admin,
        # inaktiv, oder gültiger User) ist die Response immer identisch 204 ohne Body — die
        # Verzweigung darf nach außen nie sichtbar werden.
        # E-Mail ohne Beachtung von Groß-/Kleinschreibung und Leerzeichen vergleichen; nur
        # berechtigte Konten (kein Admin, aktiv) kommen in Frage — so verdrängt ein Admin mit
        # identischer Adresse nicht das eigentliche Konto.
        email = data.email.strip()
        user = (
            User.objects.filter(email__iexact=email, is_staff=False, is_active=True)
            .order_by('id')
            .first()
        )
        if user is not None:
            PasswortResetToken.objects.filter(user=user, verwendet=False).delete()
            reset_token = PasswortResetToken.objects.create(user=user)
            try:
                send_branded_mail_rate_limited(
                    subject='Passwort zurücksetzen — BSApp - Bennu',
                    template_name='emails/passwort_reset.html',
                    context={
                        'username': user.username,
                        'token': str(reset_token.token),
                        'ablauf_stunden': 1,
                    },
                    recipient_list=[user.email],
                )
            except Exception:
                # Fehler nur loggen: ein 500 nur für existierende Adressen wäre ein
                # Enumeration-Orakel (Issue #121).
                logger.exception('Passwort-Reset-Mail für User %s konnte nicht eingereiht werden', user.id)
        return 204, None

    @route.get('/passwort-zuruecksetzen/{token}', response=PasswortResetValidResponse, auth=None)
    def passwort_reset_validieren(self, request, token: str):
        import uuid
        _check_passwort_reset_rate_limit(request)
        _record_passwort_reset(request)
        try:
            reset_token = PasswortResetToken.objects.get(token=uuid.UUID(token))
        except (PasswortResetToken.DoesNotExist, ValueError):
            return {'valid': False}
        return {'valid': reset_token.ist_gueltig()}

    @route.post('/passwort-zuruecksetzen/{token}', response={204: None}, auth=None)
    def passwort_reset_durchfuehren(self, request, token: str, data: PasswortResetSchema):
        from ninja_jwt.token_blacklist.models import BlacklistedToken, OutstandingToken

        import uuid
        _check_passwort_reset_rate_limit(request)
        _record_passwort_reset(request)
        try:
            reset_token = PasswortResetToken.objects.select_related('user').get(token=uuid.UUID(token))
        except (PasswortResetToken.DoesNotExist, ValueError):
            raise HttpError(400, 'Link ungültig oder abgelaufen')
        if not reset_token.ist_gueltig():
            raise HttpError(400, 'Link ungültig oder abgelaufen')

        try:
            validate_password(data.new_password, user=reset_token.user)
        except DjangoValidationError as e:
            raise HttpError(400, ' '.join(e.messages))

        user = reset_token.user
        user.set_password(data.new_password)
        user.save()

        reset_token.verwendet = True
        reset_token.save()

        # Session-Kill (Issue #121): alle bestehenden Refresh-Tokens blacklisten, da ein
        # Reset oft ausgelöst wird, weil der Account kompromittiert sein könnte. Der kurzlebige
        # Access-Token (15 Min) bleibt bis zum natürlichen Ablauf gültig (dokumentiertes,
        # akzeptiertes Restrisiko — siehe Ticket).
        for outstanding in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=outstanding)

        return 204, None

    @route.get('/einladung/{token}', auth=None)
    def get_einladung(self, request, token: str):
        from vereinsverwaltung.models import VereinsEinladung
        try:
            import uuid
            einladung = VereinsEinladung.objects.select_related('verein').get(token=uuid.UUID(token))
        except (VereinsEinladung.DoesNotExist, ValueError):
            raise HttpError(404, 'Einladung nicht gefunden')
        if einladung.ist_abgelaufen():
            raise HttpError(410, 'Diese Einladung ist abgelaufen')
        return {
            'email': einladung.email,
            'club_name': einladung.verein.name,
            'role': einladung.rolle,
        }

    @route.post('/einladung/{token}/registrieren', response=UserSchema, auth=None)
    def register_via_einladung(self, request, token: str, data: EinladungRegisterSchema):
        from django.contrib.auth.models import Group
        from vereinsverwaltung.models import VereinsEinladung
        try:
            import uuid
            einladung = VereinsEinladung.objects.select_related('verein').get(token=uuid.UUID(token))
        except (VereinsEinladung.DoesNotExist, ValueError):
            raise HttpError(404, 'Einladung nicht gefunden')
        if einladung.ist_abgelaufen():
            raise HttpError(410, 'Diese Einladung ist abgelaufen')

        if User.objects.filter(username__iexact=data.username).exists():
            raise HttpError(400, 'Username already taken')
        if User.objects.filter(email=einladung.email).exists():
            raise HttpError(400, 'Email already in use')

        try:
            validate_password(data.password)
        except DjangoValidationError as e:
            raise HttpError(400, ' '.join(e.messages))

        from django.db import transaction

        from user_management.historie import gruppen_schnappschuss, protokolliere
        from user_management.models import BenutzerAenderung

        akteur = einladung.eingeladen_von
        with transaction.atomic():
            user = User.objects.create_user(
                username=data.username,
                email=einladung.email,
                password=data.password,
            )
            protokolliere(user, akteur, BenutzerAenderung.Aktion.BENUTZER_ANGELEGT)
            try:
                gruppe = Group.objects.get(name=einladung.rolle)
                user.groups.add(gruppe)
                protokolliere(user, akteur, BenutzerAenderung.Aktion.ROLLE_HINZUGEFUEGT,
                              rolle=gruppe.name)
            except Group.DoesNotExist:
                pass
            einladung.verein.mitarbeiter.add(user)
            protokolliere(user, akteur, BenutzerAenderung.Aktion.VEREIN_ZUGEORDNET,
                          verein=einladung.verein, rolle=gruppen_schnappschuss(user))
            einladung.delete()

        groups = list(user.groups.values_list('name', flat=True))
        return {'id': user.id, 'username': user.username, 'email': user.email,
                'is_staff': user.is_staff, 'groups': groups, 'permissions': []}

    @route.get('/me', response=UserSchema, auth=JWTAuth())
    def me(self, request):
        return _user_out(request.user, rolle_aus_request(request, request.user))

    @route.get('/rollen', response=RollenResponseSchema, auth=JWTAuth())
    def rollen(self, request):
        letzte = ermittle_letzte_rolle(request.user)
        return {
            'roles': [{'key': r, 'label': ROLLEN_LABELS[r]} for r in verfuegbare_rollen(request.user)],
            'last_role': letzte,
        }

    @route.put('/aktive-rolle', response=RollenResponseSchema, auth=JWTAuth())
    def set_aktive_rolle(self, request, data: AktiveRolleSchema):
        verfuegbar = verfuegbare_rollen(request.user)
        if data.role not in verfuegbar:
            raise HttpError(403, 'Du besitzt diese Rolle nicht.')
        AktiveRolle.objects.update_or_create(user=request.user, defaults={'rolle': data.role})
        return {
            'roles': [{'key': r, 'label': ROLLEN_LABELS[r]} for r in verfuegbar],
            'last_role': data.role,
        }

    @route.patch('/profile', response=UserSchema, auth=JWTAuth())
    def update_profile(self, request, data: UpdateProfileSchema):
        user = request.user
        if data.email and data.email != user.email:
            # Issue #29 — E-Mail ist Ziel des Mail-OTP-MFA und des Passwort-Reset-Kanals,
            # daher wie change_password Passwort-Bestätigung verlangen (verhindert
            # Account-Takeover-Kette bei gestohlenem Access-Token: E-Mail kapern →
            # passwort-vergessen → Reset-Link geht an Angreifer).
            if not data.current_password or not user.check_password(data.current_password):
                raise HttpError(400, 'Current password is incorrect')
            if User.objects.filter(email=data.email).exclude(pk=user.pk).exists():
                raise HttpError(400, 'Email already in use')
            user.email = data.email
            user.save()
        if data.notification_interval is not None:
            valid_werte = {c[0] for c in Benachrichtigungseinstellung.Intervall.choices}
            if data.notification_interval not in valid_werte:
                raise HttpError(400, f'Ungültiges Intervall. Gültig: {", ".join(sorted(valid_werte))}')
            einstellung, _ = Benachrichtigungseinstellung.objects.get_or_create(user=user)
            einstellung.intervall = data.notification_interval
            einstellung.save()
        if data.only_new_messages is not None:
            einstellung, _ = Benachrichtigungseinstellung.objects.get_or_create(user=user)
            einstellung.nur_neue_nachrichten = data.only_new_messages
            einstellung.save()
        if data.mfa_channel is not None:
            # Wie die E-Mail-Änderung: Passwort-Bestätigung, damit ein gestohlener Access-Token
            # den Login-Code nicht auf ein fremdes Telegram umleiten kann.
            if data.mfa_channel not in ('MAIL', 'TELEGRAM'):
                raise HttpError(400, 'Ungültiger Kanal. Gültig: MAIL, TELEGRAM.')
            if not data.current_password or not user.check_password(data.current_password):
                raise HttpError(400, 'Current password is incorrect')
            if data.mfa_channel == 'TELEGRAM' and not has_telegram_link(user):
                raise HttpError(409, 'Verknüpfe zuerst Telegram mit Deinem Konto.')
            einstellung, _ = Benachrichtigungseinstellung.objects.get_or_create(user=user)
            einstellung.mfa_kanal = data.mfa_channel
            einstellung.save()
        if data.notification_channels is not None:
            kanaele = set(data.notification_channels)
            if not kanaele or not kanaele <= {'MAIL', 'TELEGRAM'}:
                raise HttpError(400, 'Ungültige Kanäle. Gültig: MAIL, TELEGRAM (mindestens einer).')
            if 'TELEGRAM' in kanaele and not has_telegram_link(user):
                raise HttpError(409, 'Verknüpfe zuerst Telegram mit Deinem Konto.')
            einstellung, _ = Benachrichtigungseinstellung.objects.get_or_create(user=user)
            einstellung.kanal_mail = 'MAIL' in kanaele
            einstellung.kanal_telegram = 'TELEGRAM' in kanaele
            einstellung.save()
        return _user_out(user, rolle_aus_request(request, user))

    @route.post('/change-password', auth=JWTAuth())
    def change_password(self, request, data: ChangePasswordSchema):
        user = request.user
        if not user.check_password(data.current_password):
            raise HttpError(400, 'Current password is incorrect')
        try:
            validate_password(data.new_password)
        except DjangoValidationError as e:
            raise HttpError(400, ' '.join(e.messages))
        user.set_password(data.new_password)
        user.save()
        return {'detail': 'ok'}
