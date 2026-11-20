"""Schemas des Benachrichtigungssystems. Aktuell nur die öffentliche Config-Kontur (Issue #209)."""
from ninja import Schema


class NotificationConfigSchema(Schema):
    telegram_bot_username: str | None = None
