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
    region_abbreviation: str
    region_full_abbreviation: str
    region_type: str
    region_parent_id: int | None = None
    logo_url: str | None = None


class RegionCreateSchema(BaseModel):
    region_name: str = Field(max_length=200)
    region_abbreviation: str = Field(max_length=10)
    region_type: str = Field(max_length=50)
    region_parent_id: int | None = None


class RegionUpdateSchema(BaseModel):
    region_name: str | None = Field(default=None, max_length=200)
    region_abbreviation: str | None = Field(default=None, max_length=10)
    region_type: str | None = Field(default=None, max_length=50)
    region_parent_id: int | None = None


class VereinSchema(BaseModel):
    id: int
    name: str
    identifier: str
    region_id: int
    region_name: str
    region_full_abbreviation: str
    website: str = ''
    description: str = ''
    email: str = ''
    founded: int | None = None
    logo_url: str | None = None


class CreateVereinSchema(BaseModel):
    name: str
    identifier: str
    region_id: int
    website: str = ''
    description: str = ''
    email: str = ''
    founded: int | None = None

    @field_validator('description', mode='before')
    @classmethod
    def sanitize_description(cls, v: str) -> str:
        if not v:
            return v
        return nh3.clean(v, tags=_ALLOWED_HTML_TAGS)

    @field_validator('founded')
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
    founded: int | None = None

    @field_validator('description', mode='before')
    @classmethod
    def sanitize_description(cls, v: str | None) -> str | None:
        if not v:
            return v
        return nh3.clean(v, tags=_ALLOWED_HTML_TAGS)

    @field_validator('founded')
    @classmethod
    def validate_gegruendet(cls, v: int | None) -> int | None:
        if v is not None and not (1000 <= v <= 2100):
            raise ValueError('Gründungsjahr muss zwischen 1000 und 2100 liegen')
        return v


class VereinsmigliedSchema(BaseModel):
    id: int
    first_name: str
    last_name: str
    birth_year: int
    nationality: str
    member_number: str
    club_id: int
    club_name: str
    joined_on: datetime.date
    bio: str = ''
    photo_url: str | None = None
    user_id: int | None = None
    # DSGVO-Status (Issue #92): gesetzt, sobald das Mitglied per Löschen anonymisiert bzw. danach
    # vollständig (inkl. Name) anonymisiert wurde.
    gdpr_deleted_at: datetime.datetime | None = None
    fully_anonymized_at: datetime.datetime | None = None


class CreateVereinsmitgliedSchema(BaseModel):
    first_name: str
    last_name: str
    birth_year: int
    nationality: str
    member_number: str
    club_id: int
    joined_on: datetime.date

    @field_validator('birth_year')
    @classmethod
    def validate_geburtsjahr(cls, v: int) -> int:
        return _validate_geburtsjahr(v)


class EinladungSchema(BaseModel):
    email: str
    role: str  # 'Sportleiter' oder 'Ausrichter'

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
    club_name: str
    role: str


class VereinsEinladungSchema(BaseModel):
    id: int
    email: str
    role: str
    created_at: datetime.datetime


class VereinBenutzerSchema(BaseModel):
    id: int
    username: str
    email: str
    groups: list[str]


class DeleteMitgliedResultSchema(BaseModel):
    status: str  # 'geloescht' | 'anonymisiert'
    message: str


class UpdateVereinsmitgliedSchema(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    birth_year: int | None = None
    nationality: str | None = None
    member_number: str | None = None
    club_id: int | None = None
    joined_on: datetime.date | None = None
    bio: str | None = None

    @field_validator('birth_year')
    @classmethod
    def validate_geburtsjahr(cls, v: int | None) -> int | None:
        return _validate_geburtsjahr(v)

    @field_validator('bio', mode='before')
    @classmethod
    def sanitize_bio(cls, v: str | None) -> str | None:
        if not v:
            return v
        return nh3.clean(v, tags=_ALLOWED_HTML_TAGS)
