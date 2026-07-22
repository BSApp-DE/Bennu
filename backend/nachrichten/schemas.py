from datetime import datetime
from typing import Literal

import nh3
from pydantic import BaseModel, Field, field_validator, model_validator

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
    empfaenger_id: int | Literal['admins'] | None = None
    # Mehrfachempfänger (Issue #122) — nur für Ligaleiter/Admin, mit empfaenger_id mutually
    # exclusive. Bei parent_id-Antworten wird empfaenger_ids serverseitig nie beachtet (siehe
    # nachrichten/api.py:create_nachricht, parent_id-Zweig).
    empfaenger_ids: list[int] | None = None
    betreff: str = Field(max_length=255)
    text: str
    parent_id: int | None = None

    @field_validator('text', mode='before')
    @classmethod
    def sanitize_text(cls, v: str) -> str:
        if not v:
            return v
        return nh3.clean(v, tags=_ALLOWED_HTML_TAGS)

    @field_validator('empfaenger_ids')
    @classmethod
    def empfaenger_ids_nicht_leer_und_dedupliziert(cls, v: list[int] | None) -> list[int] | None:
        if v is None:
            return v
        if not v:
            raise ValueError('empfaenger_ids darf nicht leer sein')
        return list(dict.fromkeys(v))

    @model_validator(mode='after')
    def genau_ein_empfaenger_feld(self):
        if (self.empfaenger_id is None) == (self.empfaenger_ids is None):
            raise ValueError('Entweder empfaenger_id oder empfaenger_ids angeben (genau eines von beiden)')
        return self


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
    # Issue #144 — Vereinszuordnung + Rolle für die Empfängerauswahl im Frontend (Anzeige
    # "Username (Verein)" bzw. "Username (Ligaleiter)", außerdem Basis für den Rollenfilter).
    vereine: list[str] = []
    rolle: Literal['ligaleiter', 'ausrichter', 'sportleiter'] | None = None


class UngelesenAnzahlSchema(BaseModel):
    anzahl: int
