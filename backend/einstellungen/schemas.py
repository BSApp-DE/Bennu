from typing import Optional

from ninja import Schema


class AppSettingsSchema(Schema):
    """Typisiertes Schema für den Frontend-Store (nur nicht-geheime Kernwerte)."""
    current_sport_year: int


class UpdateAppSettingsSchema(Schema):
    current_sport_year: Optional[int] = None


class AppSettingItemSchema(Schema):
    """Einzelne Einstellung für die Admin-Übersicht."""
    key: str
    value: Optional[str]  # None bei Secrets — Wert wird nie zurückgegeben
    is_secret: bool
    is_set: bool  # True wenn ein Wert vorhanden ist (relevant bei Secrets)


class BulkUpdateItemSchema(Schema):
    key: str
    value: str
    is_secret: bool = False


class BulkUpdateSchema(Schema):
    settings: list[BulkUpdateItemSchema]
