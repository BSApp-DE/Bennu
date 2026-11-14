import datetime
from typing import Any, Optional

from ninja import Schema
from pydantic import Field, field_validator


class NaechsterWettkampftagSchema(Schema):
    id: int
    datum: datetime.date
    tag: int
    ortsname: str
    ortsinfo: str
    beginn: str
    ausrichter_name: Optional[str]
    veranstaltung_name: str
    liga_name: str
    liga_id: int
    veranstaltung_id: int


class TerminLigaSchema(Schema):
    id: int
    name: str


class NaechsterTerminTagSchema(Schema):
    """Ein Termintag der Startseite: alle Wettkampftage eines Datums (Issue #166)."""
    datum: datetime.date
    anzahl: int  # tatsächliche Zahl der Termine an diesem Datum (auch wenn `termine` gekappt ist)
    ligen: list[TerminLigaSchema]
    termine: list[NaechsterWettkampftagSchema]


class HomepageConfigOut(Schema):
    widgets: list[dict[str, Any]]


class HomepageConfigIn(Schema):
    widgets: list[dict[str, Any]]


class WidgetTitelbildSchema(Schema):
    widget_id: str
    titelbild_url: str


class NewsBeitragListSchema(Schema):
    id: int
    titel: str
    auszug: str
    veroeffentlicht_am: datetime.date
    bild_url: Optional[str] = None


class NewsBeitragDetailSchema(NewsBeitragListSchema):
    text: str


class NewsBeitragAdminSchema(NewsBeitragDetailSchema):
    erstellt_am: datetime.datetime


class NewsBeitragIn(Schema):
    titel: str = Field(min_length=1, max_length=150)
    text: str
    veroeffentlicht_am: Optional[datetime.date] = None

    @field_validator('titel', mode='before')
    @classmethod
    def _trim_titel(cls, v):
        return v.strip() if isinstance(v, str) else v


class NewsBeitragPatch(Schema):
    titel: Optional[str] = Field(default=None, min_length=1, max_length=150)
    text: Optional[str] = None
    veroeffentlicht_am: Optional[datetime.date] = None

    @field_validator('titel', mode='before')
    @classmethod
    def _trim_titel(cls, v):
        return v.strip() if isinstance(v, str) else v


class NewsBildSchema(Schema):
    bild_url: str


# Obergrenze für den Berichtstext (Zeichen, vor der Bereinigung) — schützt vor Stored-DoS (M1, #158)
TEXT_MAX = 50_000


def _validate_http_url(v):
    if v is None or v == '':
        return v
    from urllib.parse import urlparse
    if not isinstance(v, str):
        raise ValueError('Ungültiger Link.')
    v = v.strip()
    parsed = urlparse(v)
    if parsed.scheme not in ('http', 'https') or not parsed.netloc:
        raise ValueError('Der Link muss mit http:// oder https:// beginnen.')
    # Security-Review N7 (#164): keine Leer-/Steuerzeichen im Link, keine Zugangsdaten (Userinfo),
    # die einen anderen Host vortäuschen könnten (https://vertraut.de@boese.de)
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in v):
        raise ValueError('Der Link darf keine Leer- oder Steuerzeichen enthalten.')
    if parsed.username is not None or parsed.password is not None or '@' in parsed.netloc:
        raise ValueError('Der Link darf keine Zugangsdaten enthalten.')
    return v


class LigaBerichtListSchema(Schema):
    """Öffentlich: bewusst ohne Ersteller/Bearbeiter."""
    id: int
    titel: str
    auszug: str
    veroeffentlicht_am: datetime.date
    bild_url: Optional[str] = None
    quelle: str
    liga_id: int
    liga_name: str


class LigaBerichtDetailSchema(LigaBerichtListSchema):
    text: str
    quelle_url: str
    autor: str


class LigaBerichtAdminSchema(LigaBerichtDetailSchema):
    teaser: str
    erstellt_am: datetime.datetime
    erstellt_von_name: Optional[str] = None
    zuletzt_bearbeitet_von_name: Optional[str] = None
    zuletzt_bearbeitet_am: datetime.datetime


class LigaBerichtIn(Schema):
    liga_id: int
    titel: str = Field(min_length=1, max_length=150)
    text: str = Field(max_length=TEXT_MAX)
    veroeffentlicht_am: Optional[datetime.date] = None
    teaser: str = Field(default='', max_length=250)
    autor: Optional[str] = Field(default=None, max_length=100)
    quelle: str = Field(default='', max_length=150)
    quelle_url: str = Field(default='', max_length=200)

    @field_validator('titel', 'quelle', 'teaser', 'autor', mode='before')
    @classmethod
    def _trim(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator('quelle_url', mode='before')
    @classmethod
    def _url(cls, v):
        return _validate_http_url(v)


class LigaBerichtPatch(Schema):
    liga_id: Optional[int] = None
    titel: Optional[str] = Field(default=None, min_length=1, max_length=150)
    text: Optional[str] = Field(default=None, max_length=TEXT_MAX)
    veroeffentlicht_am: Optional[datetime.date] = None
    teaser: Optional[str] = Field(default=None, max_length=250)
    autor: Optional[str] = Field(default=None, max_length=100)
    quelle: Optional[str] = Field(default=None, max_length=150)
    quelle_url: Optional[str] = Field(default=None, max_length=200)

    @field_validator('titel', 'quelle', 'teaser', 'autor', mode='before')
    @classmethod
    def _trim(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator('quelle_url', mode='before')
    @classmethod
    def _url(cls, v):
        return _validate_http_url(v)
