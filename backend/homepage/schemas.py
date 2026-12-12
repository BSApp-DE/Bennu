import datetime
from typing import Any, Literal, Optional

from ninja import Schema
from pydantic import Field, field_validator


class NaechsterWettkampftagSchema(Schema):
    id: int
    date: datetime.date
    day_number: int
    location_name: str
    location_info: str
    start_time: str
    host_name: Optional[str]
    event_name: str
    league_name: str
    league_id: int
    # Landesverband der Liga (nächste übergeordnete Region vom Typ „Landesverband“), z.B. um gleichnamige
    # Ligen verschiedener Landesverbände zu unterscheiden; None, wenn keiner im Regionenbaum liegt
    event_id: int
    association_name: Optional[str] = None


class TerminLigaSchema(Schema):
    id: int
    name: str


class NaechsterTerminTagSchema(Schema):
    """Ein Termintag der Startseite: alle Wettkampftage eines Datums (Issue #166)."""
    date: datetime.date
    count: int  # tatsächliche Zahl der Termine an diesem Datum (auch wenn `appointments` gekappt ist)
    leagues: list[TerminLigaSchema]
    appointments: list[NaechsterWettkampftagSchema]


class HomepageConfigOut(Schema):
    widgets: list[dict[str, Any]]


class HomepageConfigIn(Schema):
    widgets: list[dict[str, Any]]


class WidgetTitelbildSchema(Schema):
    widget_id: str
    cover_image_url: str


class NewsBeitragListSchema(Schema):
    id: int
    title: str
    excerpt: str
    published_on: datetime.date
    image_url: Optional[str] = None


class NewsBeitragDetailSchema(NewsBeitragListSchema):
    text: str


class NewsBeitragAdminSchema(NewsBeitragDetailSchema):
    created_at: datetime.datetime


class NewsBeitragIn(Schema):
    title: str = Field(min_length=1, max_length=150)
    text: str
    published_on: Optional[datetime.date] = None

    @field_validator('title', mode='before')
    @classmethod
    def _trim_titel(cls, v):
        return v.strip() if isinstance(v, str) else v


class NewsBeitragPatch(Schema):
    title: Optional[str] = Field(default=None, min_length=1, max_length=150)
    text: Optional[str] = None
    published_on: Optional[datetime.date] = None

    @field_validator('title', mode='before')
    @classmethod
    def _trim_titel(cls, v):
        return v.strip() if isinstance(v, str) else v


class NewsBildSchema(Schema):
    image_url: str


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
    title: str
    excerpt: str
    published_on: datetime.date
    image_url: Optional[str] = None
    source: str
    league_id: int
    league_name: str


class LigaBerichtDetailSchema(LigaBerichtListSchema):
    text: str
    source_url: str
    author: str


class LigaBerichtAdminSchema(LigaBerichtDetailSchema):
    teaser: str
    created_at: datetime.datetime
    created_by_name: Optional[str] = None
    last_edited_by_name: Optional[str] = None
    last_edited_at: datetime.datetime


class LigaBerichtIn(Schema):
    league_id: int
    title: str = Field(min_length=1, max_length=150)
    text: str = Field(max_length=TEXT_MAX)
    published_on: Optional[datetime.date] = None
    teaser: str = Field(default='', max_length=250)
    author: Optional[str] = Field(default=None, max_length=100)
    source: str = Field(default='', max_length=150)
    source_url: str = Field(default='', max_length=200)

    @field_validator('title', 'source', 'teaser', 'author', mode='before')
    @classmethod
    def _trim(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator('source_url', mode='before')
    @classmethod
    def _url(cls, v):
        return _validate_http_url(v)


class LigaBerichtPatch(Schema):
    league_id: Optional[int] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=150)
    text: Optional[str] = Field(default=None, max_length=TEXT_MAX)
    published_on: Optional[datetime.date] = None
    teaser: Optional[str] = Field(default=None, max_length=250)
    author: Optional[str] = Field(default=None, max_length=100)
    source: Optional[str] = Field(default=None, max_length=150)
    source_url: Optional[str] = Field(default=None, max_length=200)

    @field_validator('title', 'source', 'teaser', 'author', mode='before')
    @classmethod
    def _trim(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator('source_url', mode='before')
    @classmethod
    def _url(cls, v):
        return _validate_http_url(v)


class AboutEntryIn(Schema):
    date: datetime.date
    title: str = Field(min_length=1, max_length=150)
    text: str

    @field_validator('title', mode='before')
    @classmethod
    def _trim_titel(cls, v):
        return v.strip() if isinstance(v, str) else v


class AboutEntryPatch(Schema):
    date: Optional[datetime.date] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=150)
    text: Optional[str] = None

    @field_validator('title', mode='before')
    @classmethod
    def _trim_titel(cls, v):
        return v.strip() if isinstance(v, str) else v


class AboutEntrySchema(Schema):
    id: int
    date: datetime.date
    title: str
    text: str
    # Anzeige-Granularität im Zeitstrahl (Geschäftsregel, im Backend berechnet)
    display: Literal['year', 'month', 'day']
