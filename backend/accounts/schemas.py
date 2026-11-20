import re
from typing import Literal

from pydantic import BaseModel, field_validator, model_validator

# Deckt sich mit Djangos UnicodeUsernameValidator (Standardregel für den User-Model-Username) —
# ORM-Validatoren greifen aber nur bei full_clean()/Formularen, nicht bei create_user(), daher
# hier explizit auf Pydantic-Ebene erzwungen (u.a. keine Leerzeichen möglich).
_USERNAME_RE = re.compile(r'^[\w.@+-]+$')
_VEREIN_NUMMER_RE = re.compile(r'[A-Z0-9]{1,20}')


def _validate_username(v: str) -> str:
    if not _USERNAME_RE.match(v):
        raise ValueError(
            'Benutzername darf nur Buchstaben, Ziffern und @/./+/-/_ enthalten (keine Leerzeichen).'
        )
    return v


class UpdateProfileSchema(BaseModel):
    email: str | None = None
    notification_interval: str | None = None
    only_new_messages: bool | None = None
    notification_channels: list[str] | None = None  # 'MAIL' und/oder 'TELEGRAM' (Issue #213)
    mfa_channel: str | None = None  # Login-Code per 'MAIL' oder 'TELEGRAM' (Issue #215)
    current_password: str | None = None  # Pflicht, wenn email gesetzt wird (Issue #29)


class ChangePasswordSchema(BaseModel):
    current_password: str
    new_password: str
    new_password_confirm: str

    @model_validator(mode='after')
    def passwords_match(self) -> 'ChangePasswordSchema':
        if self.new_password != self.new_password_confirm:
            raise ValueError('Passwords do not match')
        return self


class CaptchaChallengeSchema(BaseModel):
    enabled: bool
    salt: str = ''
    difficulty: int = 0
    issued_at: int = 0
    expires_at: int = 0
    signature: str = ''


class CaptchaSolutionSchema(BaseModel):
    salt: str
    difficulty: int
    issued_at: int
    expires_at: int
    signature: str
    nonce: str


class RegisterSchema(BaseModel):
    username: str
    email: str
    password: str
    password_confirm: str
    # Issue #79 — Selbstregistrierung legt den Verein des Sportleiters mit an.
    club_name: str
    club_number: str
    region_id: int
    # Issue #85 — bewusst optional: Prüfung im Handler (403 gewinnt vor Validierung, abschaltbar).
    captcha: CaptchaSolutionSchema | None = None
    website: str | None = None  # Honeypot, muss leer bleiben

    @field_validator('username')
    @classmethod
    def username_valid(cls, v: str) -> str:
        return _validate_username(v)

    @field_validator('club_name')
    @classmethod
    def club_name_valid(cls, v: str) -> str:
        v = v.strip()
        if not 1 <= len(v) <= 50:
            raise ValueError('Vereinsname muss 1 bis 50 Zeichen lang sein.')
        return v

    @field_validator('club_number')
    @classmethod
    def club_number_valid(cls, v: str) -> str:
        # Issue #88 — dasselbe Format wie das Frontend erzwingen; .upper() normalisiert, damit die
        # (case-sensitive) Duplikatprüfung auf der Vereinskennung konsistent greift.
        v = v.strip().upper()
        if not _VEREIN_NUMMER_RE.fullmatch(v):
            raise ValueError(
                'Die Vereinsnummer darf nur Großbuchstaben und Ziffern enthalten (max. 20 Zeichen).'
            )
        return v

    @model_validator(mode='after')
    def passwords_match(self) -> 'RegisterSchema':
        if self.password != self.password_confirm:
            raise ValueError('Passwords do not match')
        return self


class PasswortVergessenSchema(BaseModel):
    email: str


class PasswortResetSchema(BaseModel):
    new_password: str
    new_password_confirm: str

    @model_validator(mode='after')
    def passwords_match(self) -> 'PasswortResetSchema':
        if self.new_password != self.new_password_confirm:
            raise ValueError('Passwords do not match')
        return self


class EinladungRegisterSchema(BaseModel):
    username: str
    password: str
    password_confirm: str

    @field_validator('username')
    @classmethod
    def username_valid(cls, v: str) -> str:
        return _validate_username(v)

    @model_validator(mode='after')
    def passwords_match(self) -> 'EinladungRegisterSchema':
        if self.password != self.password_confirm:
            raise ValueError('Passwords do not match')
        return self


class UserSchema(BaseModel):
    id: int
    username: str
    email: str
    is_staff: bool
    groups: list[str] = []
    permissions: list[str] = []
    notification_interval: str = 'TAEGLICH'
    only_new_messages: bool = False
    notification_channels: list[str] = ['MAIL']
    mfa_channel: str = 'MAIL'
    roles: list[str] = []
    last_role: str | None = None

    model_config = {'from_attributes': True}


class RolleSchema(BaseModel):
    key: str
    label: str


class RollenResponseSchema(BaseModel):
    roles: list[RolleSchema]
    last_role: str | None = None


class AktiveRolleSchema(BaseModel):
    role: Literal['ADMIN', 'LIGALEITER', 'SPORTLEITER', 'AUSRICHTER']
