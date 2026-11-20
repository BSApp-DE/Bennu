"""Telegram-Webhook (Issue #211).

``auth=None`` ist hier bewusst: Telegram schickt keinen JWT. Die Echtheit wird über das Secret im
Header ``X-Telegram-Bot-Api-Secret-Token`` geprüft (``hmac.compare_digest``). Der Body wird erst
nach der Secret-Prüfung gelesen, damit Unbefugte nie in die Verarbeitung gelangen.
"""
import hmac
import logging

from django.conf import settings
from ninja.errors import HttpError
from pydantic import ValidationError
from ninja_extra import api_controller, route

from . import bot
from .config import telegram_enabled
from .schemas import TelegramUpdate, WebhookResponse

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
