import datetime
from typing import Any, Optional

from ninja import Schema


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
