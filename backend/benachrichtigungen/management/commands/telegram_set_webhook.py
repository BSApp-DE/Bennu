from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from benachrichtigungen.channels import telegram
from benachrichtigungen.config import telegram_enabled


class Command(BaseCommand):
    help = 'Registriert den Telegram-Webhook (POST /api/telegram/webhook) bei Telegram.'

    def add_arguments(self, parser):
        parser.add_argument('--url', help='Öffentliche Webhook-URL (Default: FRONTEND_URL + /api/telegram/webhook)')

    def handle(self, *args, **options):
        if not telegram_enabled():
            raise CommandError('TELEGRAM_BOT_TOKEN ist nicht gesetzt.')
        secret = getattr(settings, 'TELEGRAM_WEBHOOK_SECRET', '')
        if not secret:
            raise CommandError('TELEGRAM_WEBHOOK_SECRET ist nicht gesetzt.')
        url = options['url'] or f"{settings.FRONTEND_URL.rstrip('/')}/api/telegram/webhook"
        if not url.startswith('https://'):
            raise CommandError('Telegram akzeptiert nur HTTPS-Webhook-URLs.')
        try:
            telegram.set_webhook(url, secret)
        except telegram.TelegramError as e:
            raise CommandError(str(e)) from None
        self.stdout.write(self.style.SUCCESS(f'Webhook gesetzt: {url}'))
