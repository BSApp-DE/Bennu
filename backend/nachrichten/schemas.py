import html
import re
from datetime import datetime
from typing import Literal

import nh3
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from pydantic import BaseModel, Field, field_validator, model_validator

from accounts.schemas import CaptchaSolutionSchema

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


# ── Zugangsanfrage Ligaleiter (Issue #95) ─────────────────────────────────────

_TELEFON_RE = re.compile(r'[0-9+()\-/ ]+')
_NACHRICHT_MAX_LAENGE = 2000


def _einzeiler(v: str, label: str, max_len: int) -> str:
    """Trimmt und verbietet Steuer-/Zeilenumbruchzeichen (Header-/Mail-Injection-Schutz)."""
    v = v.strip()
    if any(ord(c) < 32 or ord(c) == 127 or c in '\x85\u2028\u2029' for c in v):
        raise ValueError(f'{label} darf keine Zeilenumbrüche enthalten.')
    if not 1 <= len(v) <= max_len:
        raise ValueError(f'{label} muss 1 bis {max_len} Zeichen lang sein.')
    return v


def nachricht_klartext(text_html: str) -> str:
    """Klartext (ohne Tags, Entities aufgelöst, Whitespace normalisiert) einer HTML-Nachricht."""
    return ' '.join(html.unescape(nh3.clean(text_html, tags=set())).split())


class ZugangAnfrageSchema(BaseModel):
    name: str
    email: str
    telefon: str | None = None
    region: str
    uebergeordnete_liga_id: int | None = None
    # HTML aus dem RichTextEditor; wird serverseitig mit nh3 bereinigt
    nachricht: str
    captcha: CaptchaSolutionSchema | None = None
    website: str | None = None  # Honeypot, muss leer bleiben

    @field_validator('name')
    @classmethod
    def name_valid(cls, v: str) -> str:
        return _einzeiler(v, 'Name', 100)

    @field_validator('region')
    @classmethod
    def region_valid(cls, v: str) -> str:
        return _einzeiler(v, 'Region', 100)

    @field_validator('email')
    @classmethod
    def email_valid(cls, v: str) -> str:
        v = _einzeiler(v, 'E-Mail-Adresse', 254)
        try:
            validate_email(v)
        except DjangoValidationError:
            raise ValueError('Bitte gib eine gültige E-Mail-Adresse an.')
        return v

    @field_validator('telefon')
    @classmethod
    def telefon_valid(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not v:
            return None
        if len(v) > 30 or not _TELEFON_RE.fullmatch(v):
            raise ValueError(
                'Die Telefonnummer darf höchstens 30 Zeichen lang sein und nur Ziffern sowie + ( ) - / und Leerzeichen enthalten.'
            )
        return v

    @field_validator('nachricht')
    @classmethod
    def nachricht_valid(cls, v: str) -> str:
        cleaned = nh3.clean(v, tags=_ALLOWED_HTML_TAGS).strip()
        laenge = len(nachricht_klartext(cleaned))
        if laenge < 1:
            raise ValueError('Die Nachricht darf nicht leer sein.')
        if laenge > _NACHRICHT_MAX_LAENGE:
            raise ValueError(f'Die Nachricht darf höchstens {_NACHRICHT_MAX_LAENGE} Zeichen lang sein.')
        return cleaned
