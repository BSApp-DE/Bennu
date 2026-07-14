"""Django-View für den MFA-Schritt im Django-Admin-Login."""
import secrets

import pyotp
from django.core.cache import cache
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods
from ninja.errors import HttpError

from .api import (
    _check_mfa_verify_limit,
    _mfa_mail_key,
    _mfa_pending_key,
    _record_mfa_verify_failure,
    _reset_mfa_verify_failures,
    _send_mail_otp,
    _store_mfa_pending,
)
from .models import UserTOTP


def _has_totp(user) -> bool:
    try:
        return user.totp.is_active
    except UserTOTP.DoesNotExist:
        return False


def _admin_mfa_rate_limit_key(request) -> str:
    # An eine pro Session einmalig generierte ID gebunden statt an ein
    # rotierendes Token: bleibt über Resend/Seiten-Reload innerhalb derselben
    # Admin-Session stabil (Sperre nicht per Reload umgehbar), wird aber bei
    # einer neuen Session automatisch frisch vergeben — deckt auch TOTP ab,
    # das gar keinen mfa_token besitzt (Issue #110).
    if 'admin_mfa_attempt_id' not in request.session:
        request.session['admin_mfa_attempt_id'] = secrets.token_urlsafe(16)
    return f'admin-mfa-{request.session["admin_mfa_attempt_id"]}'


@require_http_methods(['GET', 'POST'])
def admin_mfa_verify(request):
    if not request.user.is_authenticated:
        return HttpResponseRedirect(f'/django-admin/login/?next={request.path}')

    _raw_next = request.GET.get('next') or request.POST.get('next') or ''
    next_url = (
        _raw_next
        if url_has_allowed_host_and_scheme(
            _raw_next, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        )
        else '/django-admin/'
    )
    has_totp = _has_totp(request.user)
    has_email = bool(request.user.email)

    # Kein MFA möglich → direkt durchlassen
    if not has_totp and not has_email:
        request.session['admin_mfa_verified'] = True
        return HttpResponseRedirect(next_url)

    method = 'totp' if has_totp else 'mail'
    error = None

    if request.method == 'GET':
        resend = request.GET.get('resend') == '1'
        # Beim ersten Aufruf (oder Resend) Mail-OTP senden
        if method == 'mail' and (resend or 'admin_mfa_token' not in request.session):
            mfa_token = _store_mfa_pending(request.user.id, 'mail')
            _send_mail_otp(request.user, mfa_token)
            request.session['admin_mfa_token'] = mfa_token

    if request.method == 'POST':
        code = request.POST.get('code', '').strip()
        valid = False
        rate_limit_key = _admin_mfa_rate_limit_key(request)

        try:
            _check_mfa_verify_limit(rate_limit_key)
        except HttpError:
            error = 'Zu viele Versuche. Bitte in einigen Minuten erneut versuchen.'
        else:
            if method == 'totp':
                totp = pyotp.TOTP(request.user.totp.secret)
                valid = totp.verify(code, valid_window=1)
            else:
                mfa_token = request.session.get('admin_mfa_token')
                mail_data = cache.get(_mfa_mail_key(request.user.id))
                if mail_data and mail_data.get('mfa_token') == mfa_token and mail_data['code'] == code:
                    cache.delete(_mfa_mail_key(request.user.id))
                    cache.delete(_mfa_pending_key(mfa_token))
                    valid = True

            if valid:
                _reset_mfa_verify_failures(rate_limit_key)
                request.session['admin_mfa_verified'] = True
                request.session.pop('admin_mfa_token', None)
                request.session.pop('admin_mfa_attempt_id', None)
                return HttpResponseRedirect(next_url)
            else:
                _record_mfa_verify_failure(rate_limit_key)
                error = 'Ungültiger Code. Bitte erneut versuchen.'

    return render(request, 'accounts/admin_mfa.html', {
        'method': method,
        'email': request.user.email,
        'next': next_url,
        'error': error,
        'title': 'Zwei-Faktor-Authentifizierung',
        'has_permission': True,  # benötigt für Admin-Template-Context
    })
