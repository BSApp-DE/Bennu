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
