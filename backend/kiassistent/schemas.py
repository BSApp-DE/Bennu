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
    periode: Optional[str] = None
    periode_ende: Optional[datetime.datetime] = None
    budget_einheit: Optional[str] = None  # 'eur' | 'tokens'
    budget_gesamt: Optional[float] = None
    budget_verbraucht: Optional[float] = None
    budget_rest: Optional[float] = None
    stile: list[OptionSchema] = []
    umfaenge: list[OptionSchema] = []


class KiEntwurfIn(Schema):
    liga_id: int
    veranstaltung_id: Optional[int] = None
    wettkampftag_id: Optional[int] = None
    stil: StilKey
    umfang: UmfangKey
    hinweise: Optional[str] = Field(default=None, max_length=1000)
    archiv: bool = False
    stilbeispiele: bool = False

    @field_validator('hinweise', mode='before')
    @classmethod
    def _trim(cls, v):
        return v.strip() if isinstance(v, str) else v

    @model_validator(mode='after')
    def _genau_ein_bezug(self):
        if (self.veranstaltung_id is None) == (self.wettkampftag_id is None):
            raise ValueError('Bitte genau einen Bezug angeben: veranstaltung_id oder wettkampftag_id.')
        return self


class KiEntwurfOut(Schema):
    titel: str
    text_html: str
    teaser: str
    budget_einheit: str
    budget_rest: float
    input_tokens: int
    output_tokens: int


class KiLimitOut(Schema):
    detail: str
    grund: str  # 'budget' | 'cooldown' | 'parallel'
    periode_ende: Optional[datetime.datetime] = None
    retry_after: Optional[int] = None
