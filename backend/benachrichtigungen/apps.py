from django.apps import AppConfig


class BenachrichtigungenConfig(AppConfig):
    name = 'benachrichtigungen'

    def ready(self):
        from .channels import base
        from .channels.telegram_adapter import TelegramChannel

        # Der Kanal ist registriert, aber nur mit TELEGRAM_BOT_TOKEN aktiv (is_enabled).
        base.register(TelegramChannel())
