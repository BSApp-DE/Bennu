from datetime import datetime
from typing import Literal

import nh3
from pydantic import BaseModel, Field, field_validator

_ALLOWED_HTML_TAGS = {'p', 'br', 'strong', 'em', 'h2', 'h3', 'ul', 'ol', 'li'}


class NachrichtSchema(BaseModel):
    id: int
    sender_id: int | None = None
    sender_username: str | None = None
    empfaenger_id: int | None = None
    empfaenger_username: str | None = None
    betreff: str
    text: str
    parent_id: int | None = None
    broadcast_gruppe: str | None = None
    gelesen_am: datetime | None = None
    erstellt_am: datetime


class NachrichtDetailSchema(NachrichtSchema):
    thread: list[NachrichtSchema] = []
    broadcast_anzahl: int = 0


class NachrichtCreateSchema(BaseModel):
    empfaenger_id: int | Literal['admins']
    betreff: str = Field(max_length=255)
    text: str
    parent_id: int | None = None

    @field_validator('text', mode='before')
    @classmethod
    def sanitize_text(cls, v: str) -> str:
        if not v:
            return v
        return nh3.clean(v, tags=_ALLOWED_HTML_TAGS)


class BroadcastCreateSchema(BaseModel):
    veranstaltung_id: int
    betreff: str = Field(max_length=255)
    text: str

    @field_validator('text', mode='before')
    @classmethod
    def sanitize_text(cls, v: str) -> str:
        if not v:
            return v
        return nh3.clean(v, tags=_ALLOWED_HTML_TAGS)


class BroadcastResponseSchema(BaseModel):
    anzahl: int
    broadcast_gruppe: str


class EmpfaengerOptionSchema(BaseModel):
    id: int
    username: str


class UngelesenAnzahlSchema(BaseModel):
    anzahl: int
