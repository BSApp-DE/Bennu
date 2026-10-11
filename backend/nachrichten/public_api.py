"""Öffentliche Zugangsanfrage für Ligaleiter (Issue #95).

Jemand ohne Konto kann die Administratoren erreichen; die Anfrage landet als System-Nachricht
im internen Nachrichtensystem. Schutz: Proof-of-Work-Captcha (`accounts/captcha.py`) + Honeypot
+ IP-Rate-Limit. Unabhängig von `ALLOW_REGISTRATION`.
"""
from django.conf import settings
from django.core.cache import cache
from ninja.errors import HttpError
from ninja_extra import api_controller, route

from accounts import captcha
from accounts.schemas import CaptchaChallengeSchema
from backend.request_utils import get_client_ip
from wettkampf.models import Liga
from .schemas import ZugangAnfrageSchema
from .utils import benachrichtige_admins_zugangsanfrage

_ANFRAGE_RATE_LIMIT = 5
_ANFRAGE_RATE_WINDOW = 3600  # 1 Stunde
_CAPTCHA_RATE_LIMIT = 30
_CAPTCHA_RATE_WINDOW = 600  # 10 Minuten


def _zaehle(key: str, window: int) -> None:
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=window)


@api_controller('/public', tags=['Public'], auth=None)
class ZugangAnfrageController:

    @route.get('/zugang-anfragen/captcha', response=CaptchaChallengeSchema, auth=None)
    def captcha_challenge(self, request):
        key = f'zugang_captcha_issue:{get_client_ip(request)}'
        if cache.get(key, 0) >= _CAPTCHA_RATE_LIMIT:
            raise HttpError(429, 'Zu viele Anfragen. Bitte später erneut versuchen.')
        _zaehle(key, _CAPTCHA_RATE_WINDOW)
        if not settings.REGISTER_CAPTCHA_ENABLED:
            return {'enabled': False}
        return {'enabled': True, **captcha.create_challenge()}

    @route.post('/zugang-anfragen', response={204: None}, auth=None)
    def zugang_anfragen(self, request, data: ZugangAnfrageSchema):
        # Reihenfolge: Rate-Limit (429) -> Captcha/Honeypot (400) -> Lookup (404) -> Versand.
        # Jede Anfrage zählt (auch fehlgeschlagene), damit Captcha-Raten gedrosselt wird.
        key = f'zugang_anfrage:{get_client_ip(request)}'
        if cache.get(key, 0) >= _ANFRAGE_RATE_LIMIT:
            raise HttpError(429, 'Zu viele Anfragen. Bitte später erneut versuchen.')
        _zaehle(key, _ANFRAGE_RATE_WINDOW)

        if data.website:
            captcha.verify_solution(None, data.website)  # Honeypot gilt auch ohne Captcha
        if settings.REGISTER_CAPTCHA_ENABLED:
            captcha.verify_solution(data.captcha, data.website)

        liga = None
        if data.uebergeordnete_liga_id is not None:
            try:
                liga = Liga.objects.get(pk=data.uebergeordnete_liga_id)
            except Liga.DoesNotExist:
                raise HttpError(404, 'Liga nicht gefunden.')

        benachrichtige_admins_zugangsanfrage(
            data.name, data.email, data.telefon, data.region, liga, data.nachricht,
        )
        return 204, None
