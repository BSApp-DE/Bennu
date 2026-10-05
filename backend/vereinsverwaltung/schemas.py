import datetime

import nh3
from pydantic import BaseModel, Field, field_validator

from .models import GEBURTSJAHR_MIN, aktuelles_jahr

_ALLOWED_HTML_TAGS = {'p', 'br', 'strong', 'em', 'h2', 'h3', 'ul', 'ol', 'li'}


def _validate_geburtsjahr(v: int | None) -> int | None:
    """Datensparsamkeit (Issue #91): Geburtsjahr von 1900 bis zum aktuellen Jahr (dynamisch)."""
    if v is not None and not (GEBURTSJAHR_MIN <= v <= aktuelles_jahr()):
        raise ValueError(f'Geburtsjahr muss zwischen {GEBURTSJAHR_MIN} und {aktuelles_jahr()} liegen')
    return v


class RegionSchema(BaseModel):
    id: int
    region_name: str
    region_kuerzel: str
    region_kuerzel_volles: str
    region_typ: str
    region_uebergeordnet: int | None = None
    logo_url: str | None = None


class RegionCreateSchema(BaseModel):
    region_name: str = Field(max_length=200)
    region_kuerzel: str = Field(max_length=10)
    region_typ: str = Field(max_length=50)
    region_uebergeordnet: int | None = None


class RegionUpdateSchema(BaseModel):
    region_name: str | None = Field(default=None, max_length=200)
    region_kuerzel: str | None = Field(default=None, max_length=10)
    region_typ: str | None = Field(default=None, max_length=50)
    region_uebergeordnet: int | None = None


class VereinSchema(BaseModel):
    id: int
    name: str
    identifier: str
    region_id: int
    region_name: str
    region_kuerzel_volles: str
    website: str = ''
    description: str = ''
    email: str = ''
    gegruendet: int | None = None
    logo_url: str | None = None


class CreateVereinSchema(BaseModel):
    name: str
    identifier: str
    region_id: int
    website: str = ''
    description: str = ''
    email: str = ''
    gegruendet: int | None = None

    @field_validator('description', mode='before')
    @classmethod
    def sanitize_description(cls, v: str) -> str:
        if not v:
            return v
        return nh3.clean(v, tags=_ALLOWED_HTML_TAGS)

    @field_validator('gegruendet')
    @classmethod
    def validate_gegruendet(cls, v: int | None) -> int | None:
        if v is not None and not (1000 <= v <= 2100):
            raise ValueError('Gründungsjahr muss zwischen 1000 und 2100 liegen')
        return v


class UpdateVereinSchema(BaseModel):
    name: str | None = None
    identifier: str | None = None
    region_id: int | None = None
    website: str | None = None
    description: str | None = None
    email: str | None = None
    gegruendet: int | None = None

    @field_validator('description', mode='before')
    @classmethod
    def sanitize_description(cls, v: str | None) -> str | None:
        if not v:
            return v
        return nh3.clean(v, tags=_ALLOWED_HTML_TAGS)

    @field_validator('gegruendet')
    @classmethod
    def validate_gegruendet(cls, v: int | None) -> int | None:
        if v is not None and not (1000 <= v <= 2100):
            raise ValueError('Gründungsjahr muss zwischen 1000 und 2100 liegen')
        return v


class VereinsmigliedSchema(BaseModel):
    id: int
    vorname: str
    nachname: str
    geburtsjahr: int
    nationalitaet: str
    mitgliedsnummer: str
    verein_id: int
    verein_name: str
    beitrittsdatum: datetime.date
    bio: str = ''
    foto_url: str | None = None
    user_id: int | None = None
    # DSGVO-Status (Issue #92): gesetzt, sobald das Mitglied per Löschen anonymisiert bzw. danach
    # vollständig (inkl. Name) anonymisiert wurde.
    dsgvo_geloescht_am: datetime.datetime | None = None
    vollstaendig_anonymisiert_am: datetime.datetime | None = None


class CreateVereinsmitgliedSchema(BaseModel):
    vorname: str
    nachname: str
    geburtsjahr: int
    nationalitaet: str
    mitgliedsnummer: str
    verein_id: int
    beitrittsdatum: datetime.date

    @field_validator('geburtsjahr')
    @classmethod
    def validate_geburtsjahr(cls, v: int) -> int:
        return _validate_geburtsjahr(v)


class EinladungSchema(BaseModel):
    email: str
    rolle: str  # 'Sportleiter' oder 'Ausrichter'

    @field_validator('email')
    @classmethod
    def validate_email(cls, v: str) -> str:
        from django.core.exceptions import ValidationError
        from django.core.validators import validate_email as django_validate_email

        # Absichtlich KEIN strip() vor der Prüfung: Django lehnt führende/nachfolgende
        # Leerzeichen bereits von sich aus ab (validate_email('leer@example.de ') wirft),
        # ein Strip davor würde genau die geforderte Ablehnung wieder aushebeln.
        try:
            django_validate_email(v)
        except ValidationError:
            raise ValueError('Ungültige E-Mail-Adresse')
        return v


class EinladungResultSchema(BaseModel):
    status: str  # 'zugeordnet' | 'eingeladen'
    message: str


class EinladungInfoSchema(BaseModel):
    email: str
    verein_name: str
    rolle: str


class VereinsEinladungSchema(BaseModel):
    id: int
    email: str
    rolle: str
    erstellt_am: datetime.datetime


class VereinBenutzerSchema(BaseModel):
    id: int
    username: str
    email: str
    groups: list[str]


class DeleteMitgliedResultSchema(BaseModel):
    status: str  # 'geloescht' | 'anonymisiert'
    message: str


class UpdateVereinsmitgliedSchema(BaseModel):
    vorname: str | None = None
    nachname: str | None = None
    geburtsjahr: int | None = None
    nationalitaet: str | None = None
    mitgliedsnummer: str | None = None
    verein_id: int | None = None
    beitrittsdatum: datetime.date | None = None
    bio: str | None = None

    @field_validator('geburtsjahr')
    @classmethod
    def validate_geburtsjahr(cls, v: int | None) -> int | None:
        return _validate_geburtsjahr(v)

    @field_validator('bio', mode='before')
    @classmethod
    def sanitize_bio(cls, v: str | None) -> str | None:
        if not v:
            return v
        return nh3.clean(v, tags=_ALLOWED_HTML_TAGS)
