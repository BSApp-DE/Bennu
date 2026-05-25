from ninja import Schema
from typing import Optional


class AppSettingsSchema(Schema):
    """Typisiertes Schema für den Frontend-Store (nur nicht-geheime Kernwerte)."""
    aktuelles_sportjahr: int


class UpdateAppSettingsSchema(Schema):
    aktuelles_sportjahr: Optional[int] = None


class AppSettingItemSchema(Schema):
    """Einzelne Einstellung für die Admin-Übersicht."""
    key: str
    value: Optional[str]   # None bei Secrets — Wert wird nie zurückgegeben
    is_secret: bool
    is_set: bool           # True wenn ein Wert vorhanden ist (relevant bei Secrets)


class BulkUpdateItemSchema(Schema):
    key: str
    value: str
    is_secret: bool = False


class BulkUpdateSchema(Schema):
    settings: list[BulkUpdateItemSchema]
