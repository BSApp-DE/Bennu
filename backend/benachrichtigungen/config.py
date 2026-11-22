"""Konfiguration des Benachrichtigungssystems (Issue #209).

Ohne ``TELEGRAM_BOT_TOKEN`` ist der Telegram-Kanal vollständig deaktiviert.
"""
from django.conf import settings


def telegram_enabled() -> bool:
    return bool(getattr(settings, 'TELEGRAM_BOT_TOKEN', ''))


def telegram_bot_username() -> str | None:
    """Öffentlich sichtbarer Bot-Name für ``GET /api/config``; ``None`` wenn deaktiviert."""
    if not telegram_enabled():
        return None
    return getattr(settings, 'TELEGRAM_BOT_USERNAME', '') or None
