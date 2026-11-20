"""Entwicklungs-Hilfe: Telegram-Updates per Long-Polling statt Webhook (Issue #212 Folgearbeit).

Nur mit ``DEBUG=True`` (wie Huey-Immediate): lokal ist kein öffentlicher HTTPS-Webhook nötig.
Webhook und Polling schließen sich bei Telegram aus — der Command löscht deshalb beim Start
einen gesetzten Webhook (danach ggf. ``telegram_set_webhook`` erneut ausführen)."""
import logging
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from pydantic import ValidationError

from benachrichtigungen import bot
from benachrichtigungen.channels import telegram
from benachrichtigungen.config import telegram_enabled
from benachrichtigungen.schemas import TelegramUpdate

logger = logging.getLogger('benachrichtigungen')


class Command(BaseCommand):
    help = 'Holt Telegram-Updates per Long-Polling und verarbeitet sie wie der Webhook (nur DEBUG).'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true', help='Nur eine Abfrage (ohne Warten) und beenden.')

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('telegram_poll läuft nur mit DEBUG=True (Entwicklung); in Produktion den Webhook nutzen.')
        if not telegram_enabled():
            raise CommandError('TELEGRAM_BOT_TOKEN ist nicht gesetzt.')
        once = options['once']
        try:
            telegram.delete_webhook()
        except telegram.TelegramError as e:
            raise CommandError(str(e)) from None
        self.stdout.write('Polling gestartet (Webhook entfernt). Beenden mit Strg+C.')

        offset = None
        try:
            while True:
                try:
                    updates = telegram.get_updates(offset, poll_seconds=0 if once else 25)
                except telegram.TelegramError as e:
                    logger.warning('Telegram-Polling fehlgeschlagen: %s', e)
                    if once:
                        raise CommandError(str(e)) from None
                    time.sleep(3)
                    continue
                for raw in updates:
                    offset = max(offset or 0, int(raw.get('update_id', 0)) + 1)
                    self._handle(raw)
                if once:
                    return
        except KeyboardInterrupt:
            self.stdout.write('Polling beendet.')

    @staticmethod
    def _handle(raw: dict) -> None:
        try:
            update = TelegramUpdate.model_validate(raw)
        except ValidationError:
            return
        try:
            bot.handle_update(update)
        except Exception:  # noqa: BLE001 — wie der Webhook: ein Update darf das Polling nicht beenden
            logger.exception('Telegram-Update konnte nicht verarbeitet werden')
