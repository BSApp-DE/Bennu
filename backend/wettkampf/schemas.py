from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

import nh3
from ninja import Schema
from pydantic import Field, field_validator

_ALLOWED_HTML_TAGS = {'p', 'br', 'strong', 'em', 'h2', 'h3', 'ul', 'ol', 'li'}


class DisziplinSchema(Schema):
    id: int
    name: str


# ── Liga ────────────────────────────────────────────────────────────────────


class LigaDateiSchema(Schema):
    id: int
    name: str
    is_pdf: bool
    uploaded_at: datetime


class UserMiniSchema(Schema):
    id: int
    email: str


class LigaSchema(Schema):
    id: int
    name: str
    region_id: int
    region_name: str
    disziplin_id: int
    disziplin_name: str
    uebergeordnete_liga_id: Optional[int] = None
    uebergeordnete_liga_name: Optional[str] = None
    verantwortlicher_id: Optional[int] = None
    verantwortlicher_email: Optional[str] = None
    co_verantwortliche: list[UserMiniSchema] = []
    beschreibung: str
    logo_url: Optional[str] = None
    dateien: list[LigaDateiSchema] = []
    hat_veranstaltungen: bool = False
    modus: int


class CreateLigaSchema(Schema):
    name: str
    region_id: int
    disziplin_id: int
    uebergeordnete_liga_id: Optional[int] = None
    verantwortlicher_id: Optional[int] = None
    beschreibung: str = ''
    modus: int = 1

    @field_validator('modus')
    @classmethod
    def modus_valid(cls, v: int) -> int:
        if v not in (1, 2):
            raise ValueError('Modus muss 1 (Satzsystem) oder 2 (KO-System) sein')
        return v


class UpdateLigaSchema(Schema):
    name: Optional[str] = None
    region_id: Optional[int] = None
    disziplin_id: Optional[int] = None
    uebergeordnete_liga_id: Optional[int] = None
    verantwortlicher_id: Optional[int] = None
    co_verantwortliche_ids: Optional[list[int]] = None
    beschreibung: Optional[str] = None
    modus: Optional[int] = None

    @field_validator('modus', mode='before')
    @classmethod
    def modus_valid(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v not in (1, 2):
            raise ValueError('Modus muss 1 (Satzsystem) oder 2 (KO-System) sein')
        return v


# ── Veranstaltung ────────────────────────────────────────────────────────────


class StandardVorlageSchema(Schema):
    dokument_typ: str
    vorlage_id: int
    vorlage_name: str


class VeranstaltungSchema(Schema):
    id: int
    name: str
    sportjahr: int
    liga_id: int
    liga_name: str
    liga_modus: int
    ligaleiter: list[UserMiniSchema] = []
    meldedeadline: date
    groesse: int
    phase: int
    has_custom_spielplan: bool
    startgeld: Decimal
    standard_vorlagen: list[StandardVorlageSchema] = []


class SpielplanTemplateRow(Schema):
    nr: int
    beg: int
    home: int
    away: int
    scheibe_home: int | None = None
    scheibe_away: int | None = None
    parent_nr: int = 0
    parent_home: int = 0
    parent_away: int = 0


class SpielplanTemplateOut(Schema):
    rows: list[SpielplanTemplateRow]
    is_custom: bool


class SpielplanTemplateIn(Schema):
    rows: list[SpielplanTemplateRow]


class CreateVeranstaltungSchema(Schema):
    name: str
    sportjahr: int
    liga_id: int
    meldedeadline: date
    groesse: int
    startgeld: Optional[Decimal] = None

    @field_validator('groesse')
    @classmethod
    def groesse_valid(cls, v: int) -> int:
        if v not in (4, 6, 8):
            raise ValueError('Groesse muss 4, 6 oder 8 sein')
        return v


class UpdateVeranstaltungSchema(Schema):
    name: Optional[str] = None
    sportjahr: Optional[int] = None
    liga_id: Optional[int] = None
    meldedeadline: Optional[date] = None
    groesse: Optional[int] = None
    phase: Optional[int] = None
    startgeld: Optional[Decimal] = None
    # dokument_typ -> vorlage_id (oder None, um einen bestehenden Override wieder zu entfernen).
    # Nur übergebene Keys werden verändert — fehlende dokument_typ-Keys bleiben unangetastet.
    standard_vorlagen: Optional[dict[str, Optional[int]]] = None

    @field_validator('groesse', mode='before')
    @classmethod
    def groesse_valid(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v not in (4, 6, 8):
            raise ValueError('Groesse muss 4, 6 oder 8 sein')
        return v

    @field_validator('phase', mode='before')
    @classmethod
    def phase_valid(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v not in (1, 2, 3):
            raise ValueError('Phase muss 1, 2 oder 3 sein')
        return v


# ── Wettkampftag ────────────────────────────────────────────────────────────


class WettkampftagSchema(Schema):
    id: int
    veranstaltung_id: int
    veranstaltung_name: str
    veranstaltung_phase: int
    tag: int
    datum: date
    strasse: str
    plz: str
    ortsname: str
    ortsinfo: str
    beginn: str
    ausrichter_id: Optional[int] = None
    ausrichter_name: Optional[str] = None
    ausrichter_berechtigt: bool = True
    total_matches: int = 0
    scored_matches: int = 0
    liga_modus: int


class CreateWettkampftagSchema(Schema):
    # veranstaltung_id im Body statt in der URL, um URL-Konflikt mit PATCH /{id} zu vermeiden
    veranstaltung_id: int
    tag: int
    datum: date
    strasse: str = ''
    plz: str = ''
    ortsname: str = ''
    ortsinfo: str = ''
    beginn: str = ''
    ausrichter_id: Optional[int] = None
    ausrichter_berechtigt: bool = True


class UpdateWettkampftagSchema(Schema):
    tag: Optional[int] = None
    datum: Optional[date] = None
    strasse: Optional[str] = None
    plz: Optional[str] = None
    ortsname: Optional[str] = None
    ortsinfo: Optional[str] = None
    beginn: Optional[str] = None
    ausrichter_id: Optional[int] = None
    ausrichter_berechtigt: Optional[bool] = None


# ── Mannschaft ───────────────────────────────────────────────────────────────


class MannschaftSchema(Schema):
    id: int
    verein_id: int
    verein_name: str
    sportjahr: int
    nummer: int
    veranstaltung_id: Optional[int] = None
    veranstaltung_name: Optional[str] = None
    veranstaltung_phase: Optional[int] = None  # 1=Geplant, 2=Laufend, 3=Abgeschlossen
    liga_id: Optional[int] = None
    liga_name: Optional[str] = None
    disziplin_id: Optional[int] = None
    disziplin_name: Optional[str] = None
    mitglieder_count: int
    startposition: Optional[int] = None
    nummer_fixiert: bool = False
    nummer_doppelt: bool = False
    beschreibung: str = ''
    foto_url: Optional[str] = None


class CreateMannschaftSchema(Schema):
    verein_id: int
    sportjahr: int
    disziplin_id: int


class AssignMannschaftSchema(Schema):
    veranstaltung_id: int


class UebernehmeSchuetzenSchema(Schema):
    quelle_mannschaft_id: int


class UpdateMannschaftSchema(Schema):
    startposition: Optional[int] = None
    nummer: Optional[int] = None
    nummer_fixiert: Optional[bool] = None
    beschreibung: Optional[str] = None

    @field_validator('nummer')
    @classmethod
    def _nummer_positiv(cls, v):
        if v is not None and v < 1:
            raise ValueError('Mannschaftsnummer muss mindestens 1 sein')
        return v

    @field_validator('beschreibung', mode='before')
    @classmethod
    def sanitize_beschreibung(cls, v: str | None) -> str | None:
        if not v:
            return v
        return nh3.clean(v, tags=_ALLOWED_HTML_TAGS)


# ── Mannschaftsmitglied ──────────────────────────────────────────────────────


class MannschaftsmitgliedSchema(Schema):
    id: int
    mannschaft_id: int
    vereinsmitglied_id: int
    vereinsmitglied_name: str
    rueckennummer: Optional[int] = None


class CreateMannschaftsmitgliedSchema(Schema):
    vereinsmitglied_id: int
    rueckennummer: Optional[int] = None


class UpdateMannschaftsmitgliedSchema(Schema):
    rueckennummer: Optional[int] = None


# ── Durchführung: Tabelle ────────────────────────────────────────────────────

class TabellenEintragSchema(Schema):
    position: int
    mannschaft_id: int
    mannschaft_name: str
    verein_id: int
    verein_name: str
    matchpunkte: int
    matchpunkte_neg: int
    satzpunkte_netto: int
    satzpunkte_pos: int
    satzpunkte_neg: int
    startposition: Optional[int] = None
    avg_set_score: Optional[float] = None
    hat_vorteil: bool = False


class StartaufstellungSchema(Schema):
    mannschaft_ids: list[int]


class VorteilCreateSchema(Schema):
    mannschaft_id: int


# ── Durchführung: Match & Passe ──────────────────────────────────────────────

class PasseSchema(Schema):
    id: int
    match_id: int
    mannschaftsmitglied_id: int
    vereinsmitglied_name: str
    rueckennummer: Optional[int] = None
    lfd_nr: int
    ringzahl_pfeil1: Optional[int] = None
    ringzahl_pfeil2: Optional[int] = None


class MatchSchema(Schema):
    id: int
    wettkampftag_id: int
    nr: int
    begegnung: int
    mannschaft_id: Optional[int] = None
    mannschaft_name: Optional[str] = None
    scheibennummer: int
    satzpunkte: Optional[int] = None
    matchpunkte: Optional[int] = None
    strafpunkte_satz1: int
    strafpunkte_satz2: int
    strafpunkte_satz3: int
    strafpunkte_satz4: int
    strafpunkte_satz5: int
    passen: list[PasseSchema] = []
    bracket_parent_home_id: Optional[int] = None
    bracket_parent_away_id: Optional[int] = None
    vorteil_heim: Optional[bool] = None
    stechen_ausstehend: bool = False


class BegegnungSchema(Schema):
    nr: int
    begegnung: int
    match_home: MatchSchema
    match_away: MatchSchema


# ── WettkampftagToken ────────────────────────────────────────────────────────

class WettkampftagTokenSchema(Schema):
    code: str
    expires_at: datetime
    is_valid: bool
    app_link: str | None = None


# ── Schusszettel speichern ───────────────────────────────────────────────────

# Wertebereiche der Schusszettel-Eingaben. Bewusst nur Ober-/Untergrenzen und keine feste
# Strafpunkte-Staffelung (z. B. Vielfache von 10), damit eine Regeländerung keine Umprogrammierung braucht.
MAX_RINGZAHL = 10  # Ringe pro Pfeil
MAX_LFD_NR = 5  # Sätze pro Match
MAX_STRAFPUNKTE = 60  # 3 Schützen × 2 Pfeile × 10 Ringe — mehr kann eine Mannschaft pro Satz nicht schießen


class PasseInputSchema(Schema):
    id: Optional[int] = None
    mannschaftsmitglied_id: int
    lfd_nr: int = Field(ge=1, le=MAX_LFD_NR)
    ringzahl_pfeil1: Optional[int] = Field(None, ge=0, le=MAX_RINGZAHL)
    ringzahl_pfeil2: Optional[int] = Field(None, ge=0, le=MAX_RINGZAHL)


class MatchInputSchema(Schema):
    id: int
    strafpunkte_satz1: int = Field(0, ge=0, le=MAX_STRAFPUNKTE)
    strafpunkte_satz2: int = Field(0, ge=0, le=MAX_STRAFPUNKTE)
    strafpunkte_satz3: int = Field(0, ge=0, le=MAX_STRAFPUNKTE)
    strafpunkte_satz4: int = Field(0, ge=0, le=MAX_STRAFPUNKTE)
    strafpunkte_satz5: int = Field(0, ge=0, le=MAX_STRAFPUNKTE)
    passen: list[PasseInputSchema] = []
    vorteil_heim: Optional[bool] = None


class SchusszettelSaveSchema(Schema):
    match_home: MatchInputSchema
    match_away: MatchInputSchema


# ── Bracket-Fortschaltung ─────────────────────────────────────────────────────


class AdvanceBracketResponse(Schema):
    advanced_rounds: int
    updated_matches: list[int]


# ── Vorjahres-Mannschaften (Auf-/Abstieg) ────────────────────────────────────


class VorjahresMannschaftInfo(Schema):
    mannschaft_id: int
    verein_id: int
    verein_name: str
    position: int


class VorjahresLigaSection(Schema):
    liga_id: Optional[int] = None
    liga_name: Optional[str] = None
    veranstaltung_exists: bool
    mannschaften: list[VorjahresMannschaftInfo]


class VorjahresMannschaftenResponse(Schema):
    liga_darueber: VorjahresLigaSection
    eigene_liga: VorjahresLigaSection
    ligen_darunter: list[VorjahresLigaSection]


# ── Einsatzübersicht (Regelkonformitätsprüfung) ──────────────────────────────


class EinsatzVeranstaltungSchema(Schema):
    veranstaltung_id: int
    bezeichnung: str
    disziplin: str
    gleiche_disziplin: bool
    mannschaft: str
    einsaetze: list[int]


class EinsatzMitgliedSchema(Schema):
    vereinsmitglied_id: int
    vorname: str
    nachname: str
    mannschaften_aktuell: list[str]
    veranstaltungen: list[EinsatzVeranstaltungSchema]


# ── Druckvorlagen (PDFme) ─────────────────────────────────────────────────────


class DruckVorlageSchema(Schema):
    id: int
    name: str
    dokument_typ: str
    sichtbarkeit: str
    owner_id: Optional[int] = None
    template_json: dict[str, Any]
    ist_standard: bool
    # Nur gesetzt, wenn die Liste scope-bezogen (Veranstaltung) abgefragt wurde (Issue #116) —
    # markiert die Vorlage, die für diese Veranstaltung als Standard hinterlegt ist (Override
    # aus VeranstaltungDruckVorlage, sonst globaler ist_standard-Fallback).
    ist_veranstaltung_standard: bool = False
    erstellt_am: datetime
    aktualisiert_am: datetime


class CreateDruckVorlageSchema(Schema):
    name: str
    dokument_typ: str
    sichtbarkeit: str = 'privat'
    template_json: dict[str, Any]

    @field_validator('dokument_typ')
    @classmethod
    def dokument_typ_valid(cls, v: str) -> str:
        from .models import DruckVorlage

        if v not in DruckVorlage.DokumentTyp.values:
            raise ValueError(f'Ungültiger dokument_typ. Gültig: {", ".join(DruckVorlage.DokumentTyp.values)}')
        return v

    @field_validator('sichtbarkeit')
    @classmethod
    def sichtbarkeit_valid(cls, v: str) -> str:
        from .models import DruckVorlage

        if v not in DruckVorlage.Sichtbarkeit.values:
            raise ValueError(f'Ungültige Sichtbarkeit. Gültig: {", ".join(DruckVorlage.Sichtbarkeit.values)}')
        return v


class UpdateDruckVorlageSchema(Schema):
    name: Optional[str] = None
    sichtbarkeit: Optional[str] = None
    template_json: Optional[dict[str, Any]] = None

    @field_validator('sichtbarkeit')
    @classmethod
    def sichtbarkeit_valid(cls, v: Optional[str]) -> Optional[str]:
        from .models import DruckVorlage

        if v is not None and v not in DruckVorlage.Sichtbarkeit.values:
            raise ValueError(f'Ungültige Sichtbarkeit. Gültig: {", ".join(DruckVorlage.Sichtbarkeit.values)}')
        return v
