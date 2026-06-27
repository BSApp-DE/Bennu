"""Django-View für den MFA-Schritt im Django-Admin-Login."""
import pyotp
from django.core.cache import cache
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from .api import _mfa_mail_key, _mfa_pending_key, _send_mail_otp, _store_mfa_pending
from .models import UserTOTP


def _has_totp(user) -> bool:
    try:
        return user.totp.is_active
    except UserTOTP.DoesNotExist:
        return False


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
            request.session['admin_mfa_verified'] = True
            request.session.pop('admin_mfa_token', None)
            return HttpResponseRedirect(next_url)
        else:
            error = 'Ungültiger Code. Bitte erneut versuchen.'

    return render(request, 'accounts/admin_mfa.html', {
        'method': method,
        'email': request.user.email,
        'next': next_url,
        'error': error,
        'title': 'Zwei-Faktor-Authentifizierung',
        'has_permission': True,  # benötigt für Admin-Template-Context
    })
