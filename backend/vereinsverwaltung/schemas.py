import datetime
from pydantic import BaseModel


class RegionSchema(BaseModel):
    id: int
    region_name: str
    region_kuerzel: str
    region_kuerzel_volles: str
    region_typ: str
    region_uebergeordnet: int | None = None
    logo_url: str | None = None


class VereinSchema(BaseModel):
    id: int
    name: str
    identifier: str
    region_id: int
    region_name: str
    region_kuerzel_volles: str
    website: str = ''
    description: str = ''
    logo_url: str | None = None


class CreateVereinSchema(BaseModel):
    name: str
    identifier: str
    region_id: int
    website: str = ''
    description: str = ''


class UpdateVereinSchema(BaseModel):
    name: str | None = None
    identifier: str | None = None
    region_id: int | None = None
    website: str | None = None
    description: str | None = None


class VereinsmigliedSchema(BaseModel):
    id: int
    vorname: str
    nachname: str
    geburtsdatum: datetime.date
    nationalitaet: str
    mitgliedsnummer: str
    verein_id: int
    verein_name: str
    beitrittsdatum: datetime.date
    user_id: int | None = None
    kampfrichter: bool


class CreateVereinsmitgliedSchema(BaseModel):
    vorname: str
    nachname: str
    geburtsdatum: datetime.date
    nationalitaet: str
    mitgliedsnummer: str
    verein_id: int
    beitrittsdatum: datetime.date
    kampfrichter: bool = False


class EinladungSchema(BaseModel):
    email: str
    rolle: str  # 'Sportleiter' oder 'Ausrichter'


class EinladungResultSchema(BaseModel):
    status: str  # 'zugeordnet' | 'eingeladen'
    message: str


class EinladungInfoSchema(BaseModel):
    email: str
    verein_name: str
    rolle: str


class VereinBenutzerSchema(BaseModel):
    id: int
    username: str
    email: str
    groups: list[str]


class DeleteMitgliedResultSchema(BaseModel):
    status: str   # 'geloescht' | 'anonymisiert'
    message: str


class UpdateVereinsmitgliedSchema(BaseModel):
    vorname: str | None = None
    nachname: str | None = None
    geburtsdatum: datetime.date | None = None
    nationalitaet: str | None = None
    mitgliedsnummer: str | None = None
    verein_id: int | None = None
    beitrittsdatum: datetime.date | None = None
    kampfrichter: bool | None = None
