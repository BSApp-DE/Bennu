"""Telegram-Webhook (Issue #211).

``auth=None`` ist hier bewusst: Telegram schickt keinen JWT. Die Echtheit wird über das Secret im
Header ``X-Telegram-Bot-Api-Secret-Token`` geprüft (``hmac.compare_digest``). Der Body wird erst
nach der Secret-Prüfung gelesen, damit Unbefugte nie in die Verarbeitung gelangen.
"""
import hmac
import logging
import secrets

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from ninja.errors import HttpError
from accounts.auth import RollenJWTAuth
from pydantic import ValidationError
from ninja_extra import api_controller, route

from . import bot
from .config import telegram_bot_username, telegram_enabled
from .models import TelegramAccount, TelegramLinkToken
from .schemas import TelegramLinkRequestSchema, TelegramLinkStatusSchema, TelegramLinkTokenSchema, TelegramUpdate, WebhookResponse
from .link_tokens import LINK_TOKEN_TTL, hash_link_token

LINK_TOKEN_RATE_LIMIT = 5
LINK_TOKEN_RATE_WINDOW = 600  # 10 Minuten

logger = logging.getLogger('benachrichtigungen')


@api_controller('/telegram', tags=['Telegram'], auth=None)
class TelegramWebhookController:

    @route.post('/webhook', response=WebhookResponse, auth=None)
    def webhook(self, request):
        if not telegram_enabled():
            raise HttpError(404, 'Nicht gefunden.')
        secret = getattr(settings, 'TELEGRAM_WEBHOOK_SECRET', '')
        given = request.META.get('HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN', '')
        if not secret or not hmac.compare_digest(given.encode(), secret.encode()):
            raise HttpError(403, 'Forbidden')
        try:
            update = TelegramUpdate.model_validate_json(request.body)
        except ValidationError:
            return {'ok': True}  # Telegram soll ungültige Updates nicht wiederholen
        try:
            bot.handle_update(update)
        except Exception:  # noqa: BLE001 — Webhook antwortet immer 200, sonst wiederholt Telegram
            logger.exception('Telegram-Update konnte nicht verarbeitet werden')
        return {'ok': True}


@api_controller('/benachrichtigungen/telegram', tags=['Benachrichtigungen'], auth=RollenJWTAuth())
class TelegramLinkController:
    """Verknüpfung des eigenen Kontos mit Telegram (Issue #213) — ausschließlich eigene Daten.
    Welche Kanäle für interne Nachrichten gelten, wählt der Benutzer in den Profil-
    Benachrichtigungseinstellungen (``PATCH /api/auth/profile``)."""

    @staticmethod
    def _require_enabled() -> str:
        username = telegram_bot_username()
        if not telegram_enabled() or not username:
            raise HttpError(404, 'Telegram ist nicht aktiviert.')
        return username

    @route.post('/link-token', response=TelegramLinkTokenSchema)
    def create_link_token(self, request, data: TelegramLinkRequestSchema):
        username = self._require_enabled()
        user = request.user
        key = f'tg_link_token:{user.pk}'
        cache.add(key, 0, timeout=LINK_TOKEN_RATE_WINDOW)
        try:
            count = cache.incr(key)
        except ValueError:
            cache.set(key, 1, timeout=LINK_TOKEN_RATE_WINDOW)
            count = 1
        if count > LINK_TOKEN_RATE_LIMIT:
            raise HttpError(429, 'Zu viele Anfragen. Bitte später erneut versuchen.')
        # Ein gestohlener Access-Token allein darf keinen fremden Chat anbinden, der später
        # Login-Codes erhält. Der Versuch zählt oben schon gegen das Rate-Limit.
        if not user.check_password(data.current_password):
            raise HttpError(403, 'Das Passwort ist nicht korrekt.')

        token = secrets.token_urlsafe(24)
        expires_at = timezone.now() + LINK_TOKEN_TTL
        # Frühere, noch unbenutzte Tokens werden ungültig; gespeichert wird nur der Hash.
        TelegramLinkToken.objects.filter(user=user, used_at__isnull=True).delete()
        TelegramLinkToken.objects.create(token_hash=hash_link_token(token), user=user, expires_at=expires_at)
        return {
            'token': token,
            'deep_link': f'https://t.me/{username}?start=link_{token}',
            'expires_at': expires_at,
        }

    @route.get('', response=TelegramLinkStatusSchema)
    def get_status(self, request):
        return {
            'linked': TelegramAccount.objects.filter(user=request.user).exists(),
            'bot_username': telegram_bot_username(),
        }

    @route.delete('', response={204: None})
    def unlink(self, request):
        """Trennt alle Telegram-Chats vom Konto. Ein Chat mit öffentlichen Abos bleibt (nur ohne
        Benutzer) erhalten, sonst wird er gelöscht. Telegram wird als Kanal abgewählt."""
        from nachrichten.models import Benachrichtigungseinstellung

        user = request.user
        for account in TelegramAccount.objects.filter(user=user):
            if account.subscriptions.exists():
                account.user = None
                account.save(update_fields=['user'])
            else:
                account.delete()
        TelegramLinkToken.objects.filter(user=user).delete()
        Benachrichtigungseinstellung.objects.filter(user=user).update(
            kanal_telegram=False, kanal_mail=True, mfa_kanal='MAIL',
        )
        return 204, None
