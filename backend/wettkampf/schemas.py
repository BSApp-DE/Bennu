from datetime import date as DateType, datetime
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
    discipline_id: int
    discipline_name: str
    parent_league_id: Optional[int] = None
    parent_league_name: Optional[str] = None
    manager_id: Optional[int] = None
    manager_email: Optional[str] = None
    co_managers: list[UserMiniSchema] = []
    description: str
    logo_url: Optional[str] = None
    files: list[LigaDateiSchema] = []
    has_events: bool = False
    mode: int


class CreateLigaSchema(Schema):
    name: str
    region_id: int
    discipline_id: int
    parent_league_id: Optional[int] = None
    manager_id: Optional[int] = None
    description: str = ''
    mode: int = 1

    @field_validator('mode')
    @classmethod
    def modus_valid(cls, v: int) -> int:
        if v not in (1, 2):
            raise ValueError('Modus muss 1 (Satzsystem) oder 2 (KO-System) sein')
        return v


class UpdateLigaSchema(Schema):
    name: Optional[str] = None
    region_id: Optional[int] = None
    discipline_id: Optional[int] = None
    parent_league_id: Optional[int] = None
    manager_id: Optional[int] = None
    co_manager_ids: Optional[list[int]] = None
    description: Optional[str] = None
    mode: Optional[int] = None

    @field_validator('mode', mode='before')
    @classmethod
    def modus_valid(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v not in (1, 2):
            raise ValueError('Modus muss 1 (Satzsystem) oder 2 (KO-System) sein')
        return v


# ── Veranstaltung ────────────────────────────────────────────────────────────


class StandardVorlageSchema(Schema):
    document_type: str
    template_id: int
    template_name: str


class VeranstaltungSchema(Schema):
    id: int
    name: str
    sport_year: int
    league_id: int
    league_name: str
    league_mode: int
    league_managers: list[UserMiniSchema] = []
    registration_deadline: DateType
    size: int
    phase: int
    has_custom_schedule: bool
    entry_fee: Decimal
    promotion_places: int = 0
    relegation_places: int = 0
    default_templates: list[StandardVorlageSchema] = []


class SpielplanTemplateRow(Schema):
    number: int
    pair: int
    home: int
    away: int
    target_home: int | None = None
    target_away: int | None = None
    parent_number: int = 0
    parent_home: int = 0
    parent_away: int = 0


class SpielplanTemplateOut(Schema):
    rows: list[SpielplanTemplateRow]
    is_custom: bool


class SpielplanTemplateIn(Schema):
    rows: list[SpielplanTemplateRow]


class CreateVeranstaltungSchema(Schema):
    name: str
    sport_year: int
    league_id: int
    registration_deadline: DateType
    size: int
    entry_fee: Optional[Decimal] = None
    promotion_places: Optional[int] = Field(default=None, ge=0)
    relegation_places: Optional[int] = Field(default=None, ge=0)

    @field_validator('size')
    @classmethod
    def groesse_valid(cls, v: int) -> int:
        if v not in (4, 6, 8):
            raise ValueError('Groesse muss 4, 6 oder 8 sein')
        return v


class UpdateVeranstaltungSchema(Schema):
    name: Optional[str] = None
    sport_year: Optional[int] = None
    league_id: Optional[int] = None
    registration_deadline: Optional[DateType] = None
    size: Optional[int] = None
    phase: Optional[int] = None
    entry_fee: Optional[Decimal] = None
    promotion_places: Optional[int] = Field(default=None, ge=0)
    relegation_places: Optional[int] = Field(default=None, ge=0)
    # dokument_typ -> vorlage_id (oder None, um einen bestehenden Override wieder zu entfernen).
    # Nur übergebene Keys werden verändert — fehlende dokument_typ-Keys bleiben unangetastet.
    default_templates: Optional[dict[str, Optional[int]]] = None

    @field_validator('size', mode='before')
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
    event_id: int
    event_name: str
    event_phase: int
    day_number: int
    date: DateType
    street: str
    postal_code: str
    location_name: str
    location_info: str
    start_time: str
    host_id: Optional[int] = None
    host_name: Optional[str] = None
    host_authorized: bool = True
    total_matches: int = 0
    scored_matches: int = 0
    league_mode: int


class CreateWettkampftagSchema(Schema):
    # veranstaltung_id im Body statt in der URL, um URL-Konflikt mit PATCH /{id} zu vermeiden
    event_id: int
    day_number: int
    date: DateType
    street: str = ''
    postal_code: str = ''
    location_name: str = ''
    location_info: str = ''
    start_time: str = ''
    host_id: Optional[int] = None
    host_authorized: bool = True


class UpdateWettkampftagSchema(Schema):
    day_number: Optional[int] = None
    date: Optional[DateType] = None
    street: Optional[str] = None
    postal_code: Optional[str] = None
    location_name: Optional[str] = None
    location_info: Optional[str] = None
    start_time: Optional[str] = None
    host_id: Optional[int] = None
    host_authorized: Optional[bool] = None


# ── Mannschaft ───────────────────────────────────────────────────────────────


class MannschaftSchema(Schema):
    id: int
    club_id: int
    club_name: str
    sport_year: int
    number: int
    event_id: Optional[int] = None
    event_name: Optional[str] = None
    event_phase: Optional[int] = None  # 1=Geplant, 2=Laufend, 3=Abgeschlossen
    league_id: Optional[int] = None
    league_name: Optional[str] = None
    discipline_id: Optional[int] = None
    discipline_name: Optional[str] = None
    members_count: int
    start_position: Optional[int] = None
    number_pinned: bool = False
    number_duplicate: bool = False
    description: str = ''
    photo_url: Optional[str] = None


class CreateMannschaftSchema(Schema):
    club_id: int
    sport_year: int
    discipline_id: int


class LineupCompareIn(Schema):
    """Aufstellungsvergleich (#198): 1..3 Varianten à genau 3 verschiedene Mannschaftsmitglied-IDs."""
    opponent_id: Optional[int] = None
    variants: list[list[int]] = Field(min_length=1, max_length=3)

    @field_validator('variants')
    @classmethod
    def _three_distinct_each(cls, v):
        for variant in v:
            if len(variant) != 3 or len(set(variant)) != 3:
                raise ValueError('Jede Variante braucht genau 3 verschiedene Schützen.')
        return v


class LineupChancesSchema(Schema):
    win: float
    draw: float
    loss: float


class LineupSetPointsSchema(Schema):
    team: float
    opponent: float


class LineupVariantOut(Schema):
    member_ids: list[int]
    set_average: float
    set_std_dev: float
    data_basis: str  # shooters | season | mixed
    chances: Optional[LineupChancesSchema] = None
    expected_set_points: Optional[LineupSetPointsSchema] = None


class LineupCompareOut(Schema):
    team_id: int
    opponent_id: Optional[int] = None
    variants: list[LineupVariantOut]
    best_variant: Optional[int] = None
    opponent_enough_data: Optional[bool] = None


class AssignMannschaftSchema(Schema):
    event_id: int


class UebernehmeSchuetzenSchema(Schema):
    source_team_id: int


class UpdateMannschaftSchema(Schema):
    start_position: Optional[int] = None
    number: Optional[int] = None
    number_pinned: Optional[bool] = None
    description: Optional[str] = None

    @field_validator('number')
    @classmethod
    def _nummer_positiv(cls, v):
        if v is not None and v < 1:
            raise ValueError('Mannschaftsnummer muss mindestens 1 sein')
        return v

    @field_validator('description', mode='before')
    @classmethod
    def sanitize_beschreibung(cls, v: str | None) -> str | None:
        if not v:
            return v
        return nh3.clean(v, tags=_ALLOWED_HTML_TAGS)


# ── Mannschaftsmitglied ──────────────────────────────────────────────────────


class MannschaftsmitgliedSchema(Schema):
    id: int
    team_id: int
    member_id: int
    member_name: str
    back_number: Optional[int] = None


class CreateMannschaftsmitgliedSchema(Schema):
    member_id: int
    back_number: Optional[int] = None


class UpdateMannschaftsmitgliedSchema(Schema):
    back_number: Optional[int] = None


# ── Durchführung: Tabelle ────────────────────────────────────────────────────

class TabellenEintragSchema(Schema):
    position: int
    team_id: int
    team_name: str
    club_id: int
    club_name: str
    match_points: int
    match_points_neg: int
    set_points_net: int
    set_points_pos: int
    set_points_neg: int
    start_position: Optional[int] = None
    avg_set_score: Optional[float] = None
    has_advantage: bool = False


class StartaufstellungSchema(Schema):
    team_ids: list[int]


class VorteilCreateSchema(Schema):
    team_id: int


# ── Durchführung: Match & Passe ──────────────────────────────────────────────

class PasseSchema(Schema):
    id: int
    match_id: int
    team_member_id: int
    member_name: str
    back_number: Optional[int] = None
    sequence_number: int
    ring_value_arrow1: Optional[int] = None
    ring_value_arrow2: Optional[int] = None


class MatchSchema(Schema):
    id: int
    match_day_id: int
    number: int
    pairing: int
    team_id: Optional[int] = None
    team_name: Optional[str] = None
    target_number: int
    set_points: Optional[int] = None
    match_points: Optional[int] = None
    penalty_points_set1: int
    penalty_points_set2: int
    penalty_points_set3: int
    penalty_points_set4: int
    penalty_points_set5: int
    volleys: list[PasseSchema] = []
    bracket_parent_home_id: Optional[int] = None
    bracket_parent_away_id: Optional[int] = None
    advantage_home: Optional[bool] = None
    shoot_off_pending: bool = False


class BegegnungSchema(Schema):
    number: int
    pairing: int
    match_home: MatchSchema
    match_away: MatchSchema


# ── WettkampftagToken ────────────────────────────────────────────────────────

class WettkampftagPinSchema(Schema):
    code: str
    valid_until: datetime
    is_valid: bool


class VerbindungSchema(Schema):
    """Verbundene externe App; der Bearer-Token selbst wird nie ausgeliefert."""
    id: int
    device_name: str
    fingerprint: str
    connected_since: datetime
    last_active: datetime | None = None
    expires_at: datetime
    is_valid: bool


class WettkampftagVerbindungenSchema(Schema):
    pin: WettkampftagPinSchema | None = None
    connections: list[VerbindungSchema]
    app_link: str | None = None


# ── Schusszettel speichern ───────────────────────────────────────────────────

# Wertebereiche der Schusszettel-Eingaben. Bewusst nur Ober-/Untergrenzen und keine feste
# Strafpunkte-Staffelung (z. B. Vielfache von 10), damit eine Regeländerung keine Umprogrammierung braucht.
MAX_RINGZAHL = 10  # Ringe pro Pfeil
MAX_LFD_NR = 5  # Sätze pro Match
MAX_STRAFPUNKTE = 60  # 3 Schützen × 2 Pfeile × 10 Ringe — mehr kann eine Mannschaft pro Satz nicht schießen


class PasseInputSchema(Schema):
    id: Optional[int] = None
    team_member_id: int
    sequence_number: int = Field(ge=1, le=MAX_LFD_NR)
    ring_value_arrow1: Optional[int] = Field(None, ge=0, le=MAX_RINGZAHL)
    ring_value_arrow2: Optional[int] = Field(None, ge=0, le=MAX_RINGZAHL)


class MatchInputSchema(Schema):
    id: int
    penalty_points_set1: int = Field(0, ge=0, le=MAX_STRAFPUNKTE)
    penalty_points_set2: int = Field(0, ge=0, le=MAX_STRAFPUNKTE)
    penalty_points_set3: int = Field(0, ge=0, le=MAX_STRAFPUNKTE)
    penalty_points_set4: int = Field(0, ge=0, le=MAX_STRAFPUNKTE)
    penalty_points_set5: int = Field(0, ge=0, le=MAX_STRAFPUNKTE)
    volleys: list[PasseInputSchema] = []
    advantage_home: Optional[bool] = None


class SchusszettelSaveSchema(Schema):
    match_home: MatchInputSchema
    match_away: MatchInputSchema


# ── Bracket-Fortschaltung ─────────────────────────────────────────────────────


class AdvanceBracketResponse(Schema):
    advanced_rounds: int
    updated_matches: list[int]


# ── Vorjahres-Mannschaften (Auf-/Abstieg) ────────────────────────────────────


class VorjahresMannschaftInfo(Schema):
    team_id: int
    club_id: int
    club_name: str
    position: int


class VorjahresLigaSection(Schema):
    league_id: Optional[int] = None
    league_name: Optional[str] = None
    event_exists: bool
    teams: list[VorjahresMannschaftInfo]


class VorjahresMannschaftenResponse(Schema):
    league_above: VorjahresLigaSection
    own_league: VorjahresLigaSection
    leagues_below: list[VorjahresLigaSection]


# ── Einsatzübersicht (Regelkonformitätsprüfung) ──────────────────────────────


class EinsatzVeranstaltungSchema(Schema):
    event_id: int
    label: str
    discipline: str
    same_discipline: bool
    team: str
    appearances: list[int]


class EinsatzMitgliedSchema(Schema):
    member_id: int
    first_name: str
    last_name: str
    current_teams: list[str]
    events: list[EinsatzVeranstaltungSchema]


# ── Druckvorlagen (PDFme) ─────────────────────────────────────────────────────


class DruckVorlageSchema(Schema):
    id: int
    name: str
    document_type: str
    visibility: str
    owner_id: Optional[int] = None
    template_json: dict[str, Any]
    is_default: bool
    # Nur gesetzt, wenn die Liste scope-bezogen (Veranstaltung) abgefragt wurde (Issue #116) —
    # markiert die Vorlage, die für diese Veranstaltung als Standard hinterlegt ist (Override
    # aus VeranstaltungDruckVorlage, sonst globaler ist_standard-Fallback).
    is_event_default: bool = False
    created_at: datetime
    updated_at: datetime

    # ORM-Felder bleiben deutsch (Schema-Feldnamen-Regel, Issue #207) — Mapping per Resolver.
    @staticmethod
    def resolve_document_type(obj):
        return obj.dokument_typ

    @staticmethod
    def resolve_visibility(obj):
        return obj.sichtbarkeit

    @staticmethod
    def resolve_is_default(obj):
        return obj.ist_standard

    @staticmethod
    def resolve_is_event_default(obj):
        return getattr(obj, "ist_veranstaltung_standard", False)

    @staticmethod
    def resolve_created_at(obj):
        return obj.erstellt_am

    @staticmethod
    def resolve_updated_at(obj):
        return obj.aktualisiert_am


class CreateDruckVorlageSchema(Schema):
    name: str
    document_type: str
    visibility: str = 'privat'
    template_json: dict[str, Any]

    @field_validator('document_type')
    @classmethod
    def document_type_valid(cls, v: str) -> str:
        from .models import DruckVorlage

        if v not in DruckVorlage.DokumentTyp.values:
            raise ValueError(f'Ungültiger document_type. Gültig: {", ".join(DruckVorlage.DokumentTyp.values)}')
        return v

    @field_validator('visibility')
    @classmethod
    def visibility_valid(cls, v: str) -> str:
        from .models import DruckVorlage

        if v not in DruckVorlage.Sichtbarkeit.values:
            raise ValueError(f'Ungültige Sichtbarkeit. Gültig: {", ".join(DruckVorlage.Sichtbarkeit.values)}')
        return v


class UpdateDruckVorlageSchema(Schema):
    name: Optional[str] = None
    visibility: Optional[str] = None
    template_json: Optional[dict[str, Any]] = None

    @field_validator('visibility')
    @classmethod
    def visibility_valid(cls, v: Optional[str]) -> Optional[str]:
        from .models import DruckVorlage

        if v is not None and v not in DruckVorlage.Sichtbarkeit.values:
            raise ValueError(f'Ungültige Sichtbarkeit. Gültig: {", ".join(DruckVorlage.Sichtbarkeit.values)}')
        return v
