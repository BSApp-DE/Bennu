import datetime
from typing import Literal, Optional

from ninja import Schema
from pydantic import Field, field_validator, model_validator

from .prompt import STILE, UMFAENGE

StilKey = Literal[tuple(STILE)]  # type: ignore[valid-type]
UmfangKey = Literal[tuple(UMFAENGE)]  # type: ignore[valid-type]


class OptionSchema(Schema):
    key: str
    label: str


class KiStatusSchema(Schema):
    enabled: bool
    period: Optional[str] = None
    period_end: Optional[datetime.datetime] = None
    budget_unit: Optional[str] = None  # 'eur' | 'tokens'
    budget_total: Optional[float] = None
    budget_used: Optional[float] = None
    budget_remaining: Optional[float] = None
    styles: list[OptionSchema] = []
    lengths: list[OptionSchema] = []


class KiEntwurfIn(Schema):
    league_id: int
    event_id: Optional[int] = None
    match_day_id: Optional[int] = None
    style: StilKey
    length: UmfangKey
    notes: Optional[str] = Field(default=None, max_length=1000)
    archive: bool = False
    style_examples: bool = False

    @field_validator('notes', mode='before')
    @classmethod
    def _trim(cls, v):
        return v.strip() if isinstance(v, str) else v

    @model_validator(mode='after')
    def _genau_ein_bezug(self):
        if (self.event_id is None) == (self.match_day_id is None):
            raise ValueError('Bitte genau einen Bezug angeben: event_id oder match_day_id.')
        return self


class KiEntwurfOut(Schema):
    title: str
    text_html: str
    teaser: str
    budget_unit: str
    budget_remaining: float
    input_tokens: int
    output_tokens: int


class KiLimitOut(Schema):
    detail: str
    reason: str  # 'budget' | 'cooldown' | 'parallel'
    period_end: Optional[datetime.datetime] = None
    retry_after: Optional[int] = None
