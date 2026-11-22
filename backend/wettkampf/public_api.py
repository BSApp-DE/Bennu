import datetime
from collections import defaultdict
from typing import Any, Optional

from django.http import Http404
from django.shortcuts import get_object_or_404
from ninja import Schema
from ninja_extra import api_controller, route

from einstellungen.models import AppSetting
from .api import _get_tabelle, _lade_tabellen_daten, _berechne_tabelle, _calc_satz_summe
from .api._bracket import assemble_bracket
from .api.scoring import tabelle_api_out, _satzpunkte_je_satz
from .match_model import (  # noqa: F401  (Namen bleiben hier importierbar, siehe Issue #195)
    BEST_MATCH_FINISHED_SET_POINTS,
    MODEL_MAX_RINGS as FORECAST_MAX_RINGS,
    MODEL_MIN_STD as FORECAST_MIN_STD,
    forecast_match as _forecast_match,
    ring_distribution as _ring_distribution,
    team_set_sums as _team_set_sums,
)
from .models import Liga, SaisonSimulation, Veranstaltung, Wettkampftag, Match, Passe, Mannschaft
from .schemas import TabellenEintragSchema


CLOSE_SET_RINGS_OPTIONS = (1, 2, 3, 5)  # allowed ring differences for a "close" set
CLOSE_SET_RINGS_DEFAULT = 2
CLOSE_MATCH_SET_POINTS_OPTIONS = (2, 4)  # allowed set point gaps for a "close" match
CLOSE_MATCH_SET_POINTS_DEFAULT = 2
COMEBACK_DEFICIT_OPTIONS = (2, 4)  # allowed set point deficits / leads
COMEBACK_DEFICIT_DEFAULT = 4

FORECAST_MIN_SETS = 10  # completed sets per team needed for a forecast
FORECAST_CACHE_SECONDS = 300
SATZCHANCE_MIN_PFEILE = 30  # arrows a shooter needs for an individual distribution
SATZCHANCE_CACHE_SECONDS = 20  # result per match (shared by all viewers)
SATZCHANCE_SHOOTER_CACHE_SECONDS = 900  # ring distributions per shooter / event
SATZCHANCE_ARROWS_PER_SIDE = 6  # 3 shooters x 2 arrows per set
PROFILE_MIN_SETS = 10
PROFILE_VERY_CONSISTENT_BELOW = 6.0  # variation coefficient in %
PROFILE_CONSISTENT_BELOW = 10.0

CONSISTENCY_MIN_PASSES = 10
CONSISTENCY_VERY_CONSISTENT_BELOW = 20.0  # variation coefficient in %
CONSISTENCY_CONSISTENT_BELOW = 30.0


class PublicLigaSchema(Schema):
    id: int
    name: str
    discipline_name: str
    region_name: str
    parent_league_id: Optional[int]
    logo_url: Optional[str]


class PublicVeranstaltungSchema(Schema):
    id: int
    sport_year: int
    phase: int


class PublicWettkampftagSchema(Schema):
    id: int
    day_number: int
    date: datetime.date


# ── Detail-Schemas für die Liga-Detailseite ───────────────────────────────────

class PublicWettkampftagDetailSchema(Schema):
    id: int
    day_number: int
    date: datetime.date
    location_name: str
    street: str
    postal_code: str
    location_info: str
    start_time: str
    host_name: Optional[str]


class PublicVeranstaltungDetailSchema(Schema):
    id: int
    sport_year: int
    phase: int
    match_days: list[PublicWettkampftagDetailSchema]


class PublicLigaDateiSchema(Schema):
    id: int
    name: str
    is_pdf: bool


class PublicLigaDetailSchema(Schema):
    id: int
    name: str
    description: str
    discipline_name: str
    region_name: str
    parent_league_id: Optional[int]
    parent_league_name: Optional[str]
    logo_url: Optional[str]
    files: list[PublicLigaDateiSchema]
    current_event: Optional[PublicVeranstaltungDetailSchema]
    mode: int


class PublicMannschaftSchema(Schema):
    id: int
    name: str


class SchuetzeSchnittSchema(Schema):
    member_id: int
    name: str
    back_number: Optional[int]
    day_averages: list[Optional[float]]
    season_average: Optional[float]


class SchuetzeSchnittAlleSchema(Schema):
    member_id: int
    name: str
    club_name: str
    day_averages: list[Optional[float]]
    season_average: Optional[float]


class PfeilwertSatzSchema(Schema):
    arrow1: Optional[int]
    arrow2: Optional[int]


class SchuetzePfeilwerteMatchSchema(Schema):
    member_id: int
    name: str
    back_number: Optional[int]
    match_number: int
    sets: list[PfeilwertSatzSchema]
    average: Optional[float]


# ── Verein-Statistik-Schemas ─────────────────────────────────────────────────

class PublicRegionSchema(Schema):
    id: int
    name: str
    abbreviation: str
    parent_id: Optional[int]
    logo_url: Optional[str]
    # Issue #79 — voller hierarchischer Kürzel-Präfix (z. B. für die Identifier-Vorschau bei der Registrierung)
    full_abbreviation: str = ''


class PublicVereinListSchema(Schema):
    id: int
    name: str
    region: str
    region_id: int
    logo_url: Optional[str]


class PublicVereinMannschaftVaSchema(Schema):
    id: int
    league_name: str
    season: str


class PublicVereinMannschaftSchema(Schema):
    id: int
    number: int
    event: PublicVereinMannschaftVaSchema


class PublicVereinDetailSchema(Schema):
    id: int
    name: str
    region: str
    region_id: int
    logo_url: Optional[str]
    website: str
    description: str
    email: str
    founded: Optional[int]
    teams: list[PublicVereinMannschaftSchema]


class PublicMannschaftMitgliedSchema(Schema):
    id: int  # Vereinsmitglied.id — für spätere Verlinkung zur Schützen-Profilseite
    first_name: str
    last_name: str
    back_number: Optional[int]


class PublicMannschaftVereinSchema(Schema):
    id: int
    name: str


class PublicMannschaftVeranstaltungSchema(Schema):
    id: int
    league_id: int
    league_name: str
    season: str


class PublicMannschaftDetailSchema(Schema):
    id: int
    name: str
    number: int
    description: str
    photo_url: Optional[str]
    club: PublicMannschaftVereinSchema
    event: Optional[PublicMannschaftVeranstaltungSchema]
    members: list[PublicMannschaftMitgliedSchema]


class PublicSchuetzeVereinSchema(Schema):
    id: int
    name: str


class PublicSchuetzeStatistikSchema(Schema):
    event_id: int
    league_name: str
    season: str
    average: Optional[float]


class PublicSchuetzeDetailSchema(Schema):
    id: int
    first_name: str
    last_name: str
    bio: str
    photo_url: Optional[str]
    club: PublicSchuetzeVereinSchema
    statistics: list[PublicSchuetzeStatistikSchema]


class HitDistributionBucketSchema(Schema):
    ring: int
    count: int
    share: float  # percent 0-100, 1 decimal


class PublicShooterHitDistributionSchema(Schema):
    event_id: Optional[int]  # None = all seasons
    arrow_count: int
    distribution: list[HitDistributionBucketSchema]  # always 11 entries, ring 0..10


class ConsistencyStatsSchema(Schema):
    average: float
    std_dev: float
    min: Optional[float] = None
    max: Optional[float] = None
    median: Optional[float] = None


class PublicShooterConsistencySchema(Schema):
    event_id: Optional[int]  # None = all seasons
    pass_count: int
    enough_data: bool  # pass_count >= CONSISTENCY_MIN_PASSES
    set: Optional[ConsistencyStatsSchema]  # per-set sums 0-20
    arrow: Optional[ConsistencyStatsSchema]  # single arrows 0-10 (average + std_dev only)
    variation_coefficient: Optional[float]  # set.std_dev / set.average * 100, 1 decimal
    rating: Optional[str]  # very_consistent | consistent | fluctuating | None


class FormCurveDaySchema(Schema):
    match_day_id: int
    day_number: int
    date: Optional[datetime.date]
    pass_count: int
    average: float  # per arrow, 2 decimals
    moving_average: float  # last <= 3 played days incl. current, weighted by pass count


class PublicShooterFormCurveSchema(Schema):
    event_id: int
    season: str  # "2026/2027"
    season_average: Optional[float]
    days: list[FormCurveDaySchema]


class PublicTeamRecordSchema(Schema):
    team_id: int
    encounters: int  # decided encounters = wins + draws + losses
    wins: int
    draws: int
    losses: int
    sets_won: int
    sets_drawn: int
    sets_lost: int
    set_win_share: Optional[float]  # percent 0-100, 1 decimal; None without counted sets
    set_points_for: int
    set_points_against: int
    set_point_quota: Optional[float]  # for / (for + against) * 100, 1 decimal


class ComparisonTeamSchema(Schema):
    id: int
    name: str


class ComparisonEncounterSchema(Schema):
    match_id: int  # home match id (same id as /ligen/{league_id}/match/{match_id})
    match_day_id: int
    match_day_number: int
    date: Optional[datetime.date]
    set_points_for: Optional[int]
    set_points_against: Optional[int]
    match_points_for: Optional[int]
    match_points_against: Optional[int]


class PublicTeamComparisonSchema(Schema):
    team: ComparisonTeamSchema
    opponent: ComparisonTeamSchema
    wins: int  # from the view of `team`
    draws: int
    losses: int
    set_points_for: int
    set_points_against: int
    encounters: list[ComparisonEncounterSchema]  # ascending by match day


class ProfileSetResultSchema(Schema):
    rings: int  # team sum of one set (0-60), after penalty points
    set_number: int  # 1-5
    match_day_id: int
    match_day_number: int
    date: Optional[datetime.date]
    opponent_name: Optional[str]
    match_id: int  # home match id (same id as /ligen/{league_id}/match/{match_id})


class PublicTeamResultProfileSchema(Schema):
    team_id: int
    set_count: int
    enough_data: bool  # set_count >= PROFILE_MIN_SETS
    average: Optional[float]
    std_dev: Optional[float]
    variation_coefficient: Optional[float]  # percent, 1 decimal
    rating: Optional[str]  # very_consistent | consistent | fluctuating | None
    best: Optional[ProfileSetResultSchema]
    worst: Optional[ProfileSetResultSchema]


class PersonalBestContextSchema(Schema):
    league_id: int
    match_day_id: int
    match_day_number: int
    date: Optional[datetime.date]
    season: str
    opponent_name: Optional[str]
    match_id: int  # home match id (same id as /ligen/{league_id}/match/{match_id})


class PersonalBestSetSchema(PersonalBestContextSchema):
    rings: int  # 0-20
    set_number: int  # 1-5


class PersonalBestMatchSchema(PersonalBestContextSchema):
    average: float  # per arrow, 2 decimals
    rings: int
    arrow_count: int
    pass_count: int


class PublicShooterPersonalBestsSchema(Schema):
    event_id: Optional[int]  # None = all seasons
    best_set: Optional[PersonalBestSetSchema]
    best_match: Optional[PersonalBestMatchSchema]


class SetProgressionEntrySchema(Schema):
    set_number: int  # 1-5
    pass_count: int
    average: Optional[float]  # per arrow, 2 decimals; None without passes


class PublicShooterSetProgressionSchema(Schema):
    event_id: Optional[int]  # None = all seasons
    overall_average: Optional[float]  # per arrow, 2 decimals
    sets: list[SetProgressionEntrySchema]  # always 5 entries, set_number 1..5


class StandingsEncounterSchema(Schema):
    round: int  # round number within the match day
    opponent_name: Optional[str]
    match_id: int  # home match id (same id as /ligen/{league_id}/match/{match_id})
    set_points_for: Optional[int]
    set_points_against: Optional[int]
    match_points_for: Optional[int]
    match_points_against: Optional[int]
    outcome: Optional[str]  # W (win) | D (draw) | L (loss)


class StandingsDaySchema(Schema):
    match_day_id: int
    day_number: int
    date: Optional[datetime.date]
    rank: int  # standing AFTER this day
    match_points: int  # cumulative
    set_points_net: int  # cumulative
    has_advantage: bool
    day_match_points: int  # match points earned on this day
    day_set_points_for: int
    day_set_points_against: int
    day_wins: int
    day_draws: int
    day_losses: int
    encounters: list[StandingsEncounterSchema]  # all scored encounters of the team on this day, by round


class PublicTeamStandingsHistorySchema(Schema):
    team_id: int
    season: str  # "2026/2027"
    team_count: int
    days: list[StandingsDaySchema]  # one entry per scored match day, ascending


class CloseResultsCountSchema(Schema):
    total: int
    won: int
    drawn: int
    lost: int
    win_rate: Optional[float]  # won / total in percent, 1 decimal; None when total is 0


class PublicTeamCloseResultsSchema(Schema):
    team_id: int
    set_rings: int  # threshold used (ring difference of a close set)
    match_set_points: int  # threshold used (set point gap of a close match)
    sets: CloseResultsCountSchema
    matches: CloseResultsCountSchema


class ComebackDeficitsSchema(Schema):
    total: int  # encounters in which the team trailed by >= deficit set points at some point
    turned: int  # ... and won
    drawn: int
    lost: int
    comeback_rate: Optional[float]  # turned / total in percent, 1 decimal


class ComebackLeadSchema(Schema):
    total: int  # encounters in which the team led by >= deficit set points at some point
    surrendered: int  # ... and did not win (draw or loss)
    rate: Optional[float]  # surrendered / total in percent, 1 decimal


class ComebackEncounterSchema(Schema):
    match_id: int  # home match id (same id as /ligen/{league_id}/match/{match_id})
    match_day_id: int
    match_day_number: int
    date: Optional[datetime.date]
    opponent_name: Optional[str]
    type: str  # deficit | lead
    progression: list[list[int]]  # running set points [team, opponent] after each completed set
    outcome: str  # W | D | L


class PublicTeamComebackSchema(Schema):
    team_id: int
    deficit: int  # threshold used
    deficits: ComebackDeficitsSchema
    lead_surrendered: ComebackLeadSchema
    encounters: list[ComebackEncounterSchema]


class ForecastCountsSchema(Schema):
    team: int
    opponent: int


class ForecastChancesSchema(Schema):
    win: float  # percent, 1 decimal, win + draw + loss = 100
    draw: float
    loss: float


class ForecastSetPointsSchema(Schema):
    team: float
    opponent: float


class PublicTeamForecastSchema(Schema):
    team_id: int
    opponent_id: int
    enough_data: bool  # both teams have >= FORECAST_MIN_SETS completed sets
    set_counts: ForecastCountsSchema
    chances: Optional[ForecastChancesSchema] = None
    likely_set_points: Optional[ForecastSetPointsSchema] = None  # most probable final result
    knockout_mode: bool  # true: draws are split 50/50 (shoot-off)


class SatzchanceSideSchema(Schema):
    total: int  # set sum so far (rings entered minus penalty points)
    remaining_arrows: int


class SatzchanceChancesSchema(Schema):
    home_win: float  # percent, 1 decimal
    draw: float  # 1:1 (a 0:0 set is folded in, so the three values add up to 100)
    away_win: float


class PublicMatchSatzchanceSchema(Schema):
    match_id: int
    running: bool  # false: encounter finished or not started (no arrow recorded yet)
    set_number: Optional[int] = None
    home: SatzchanceSideSchema
    away: SatzchanceSideSchema
    chances: Optional[SatzchanceChancesSchema] = None
    data_basis: str  # "shooters" | "season" | "mixed"


class SeasonSimulationTeamSchema(Schema):
    team_id: int
    name: str
    current_place: Optional[int] = None
    place_probabilities: list[float]  # percent, 1 decimal, index 0 = place 1
    champion: float  # = place_probabilities[0]
    expected_place: float  # 1 decimal
    promotion_probability: float  # percent: chance to finish within the promotion places
    relegation_probability: float  # percent: chance to finish within the relegation places


class PublicSeasonSimulationSchema(Schema):
    available: bool  # false: see `reason`
    reason: Optional[str] = None  # not_enough_data | not_running | knockout_mode | not_calculated
    calculated_at: Optional[datetime.datetime] = None
    data_day: Optional[int] = None  # last match day with scored matches
    runs: Optional[int] = None
    promotion_places: int = 0
    relegation_places: int = 0
    teams: list[SeasonSimulationTeamSchema] = []


class VereinSchuetzeSchnittSchema(Schema):
    member_id: int
    name: str
    discipline_name: str
    averages: dict  # {sportjahr(int): schnitt(float)} – JSON keys become strings


class VereinSchuetzenSchnittResponseSchema(Schema):
    sport_years: list[int]
    shooters: list[VereinSchuetzeSchnittSchema]


class VereinTabellenverlaufPunktSchema(Schema):
    day_number: int
    rank: int


class VereinTabellenverlaufSerieSchema(Schema):
    sport_year: int
    label: str
    points: list[VereinTabellenverlaufPunktSchema]


class VereinTabellenverlaufLigaSchema(Schema):
    league_id: int
    league_name: str
    series: list[VereinTabellenverlaufSerieSchema]


class BegegnungErgebnisSchema(Schema):
    match_id: int
    round: int
    pairing: int
    team_id: Optional[int]
    team_name: Optional[str]
    set1: Optional[int]
    set2: Optional[int]
    set3: Optional[int]
    set4: Optional[int]
    set5: Optional[int]
    opponent_id: Optional[int]
    opponent_name: Optional[str]
    opponent_set1: Optional[int]
    opponent_set2: Optional[int]
    opponent_set3: Optional[int]
    opponent_set4: Optional[int]
    opponent_set5: Optional[int]
    set_points_home: Optional[int]
    set_points_away: Optional[int]
    match_points_home: Optional[int]
    match_points_away: Optional[int]


class MatchSchuetzeSchema(Schema):
    member_id: int
    name: str
    back_number: Optional[int]
    volleys: list[PfeilwertSatzSchema]
    average: Optional[float]


class MatchTeamSchema(Schema):
    team_id: Optional[int]
    team_name: Optional[str]
    target_number: int
    set_points: Optional[int]
    match_points: Optional[int]
    sets: list[Optional[int]]
    penalty_points: list[int]
    shooters: list[MatchSchuetzeSchema]


class PublicMatchDetailSchema(Schema):
    match_id: int
    round: int
    pairing: int
    match_day_id: int
    match_day_number: int
    date: datetime.date
    league_id: int
    league_name: str
    # Neighbouring pairings of the same match day (ordered by round, pairing), as home match ids;
    # null at the first / last pairing.
    previous_match_id: Optional[int] = None
    next_match_id: Optional[int] = None
    home: MatchTeamSchema
    away: MatchTeamSchema


# ── KO-Bracket-Schemas ───────────────────────────────────────────────────────

class BracketTeamSchema(Schema):
    team_id: Optional[int]
    team_name: Optional[str]
    placeholder: Optional[str]
    set_points: Optional[int]
    match_points: Optional[int]
    is_winner: bool


class BracketMatchSchema(Schema):
    match_id: int
    round: int
    pairing: int
    home: BracketTeamSchema
    away: BracketTeamSchema
    shoot_off_pending: bool
    bracket_parent_home_id: Optional[int]
    bracket_parent_away_id: Optional[int]


class BracketRundSchema(Schema):
    number: int
    label: str
    is_third_place_round: bool
    matches: list[BracketMatchSchema]


class PublicBracketSchema(Schema):
    league_id: int
    event_id: int
    size: int
    rounds: list[BracketRundSchema]


def _bracket_team_out(t: dict) -> dict:
    return {
        'team_id': t['mannschaft_id'],
        'team_name': t['mannschaft_name'],
        'placeholder': t['placeholder'],
        'set_points': t['satzpunkte'],
        'match_points': t['matchpunkte'],
        'is_winner': t['ist_sieger'],
    }


def _bracket_match_out(m: dict) -> dict:
    """Übersetzt die Bracket-Assembly (`assemble_bracket`, intern deutsche Keys — auch für Druckdaten
    genutzt) in die englische öffentliche Wire-Kontur (Issue #208)."""
    return {
        'match_id': m['match_id'],
        'round': m['nr'],
        'pairing': m['begegnung'],
        'home': _bracket_team_out(m['heim']),
        'away': _bracket_team_out(m['gast']),
        'shoot_off_pending': m['stechen_ausstehend'],
        'bracket_parent_home_id': m['bracket_parent_home_id'],
        'bracket_parent_away_id': m['bracket_parent_away_id'],
    }


def build_ergebnisse(wt) -> list[dict]:
    """Begegnungsergebnisse eines Wettkampftags (öffentliche Darstellung). Wird vom öffentlichen
    Endpoint und vom KI-Prompt-Builder (Issue #154) genutzt, damit beide exakt dieselben Daten sehen."""
    matches = list(
        Match.objects
        .filter(wettkampftag=wt)
        .select_related('mannschaft__verein')
        .order_by('nr', 'scheibennummer')
    )

    passen_by_match: dict = defaultdict(list)
    for p in Passe.objects.filter(match__wettkampftag=wt).only(
            'match_id', 'lfd_nr', 'ringzahl_pfeil1', 'ringzahl_pfeil2'
    ):
        passen_by_match[p.match_id].append(p)

    grouped: dict = defaultdict(list)
    for m in matches:
        grouped[(m.nr, m.begegnung)].append(m)

    def _name(match):
        if not match.mannschaft_id:
            return None
        try:
            return f'{match.mannschaft.verein.name} {match.mannschaft.nummer}'
        except Exception:
            return None

    result = []
    for (nr, beg), pair in sorted(grouped.items()):
        if len(pair) != 2:
            continue
        heim = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
        gast = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])

        result.append({
            'match_id': heim.id,
            'round': nr,
            'pairing': beg,
            'team_id': heim.mannschaft_id,
            'team_name': _name(heim),
            'set1': _calc_satz_summe(heim, 1, passen_by_match),
            'set2': _calc_satz_summe(heim, 2, passen_by_match),
            'set3': _calc_satz_summe(heim, 3, passen_by_match),
            'set4': _calc_satz_summe(heim, 4, passen_by_match),
            'set5': _calc_satz_summe(heim, 5, passen_by_match),
            'opponent_id': gast.mannschaft_id,
            'opponent_name': _name(gast),
            'opponent_set1': _calc_satz_summe(gast, 1, passen_by_match),
            'opponent_set2': _calc_satz_summe(gast, 2, passen_by_match),
            'opponent_set3': _calc_satz_summe(gast, 3, passen_by_match),
            'opponent_set4': _calc_satz_summe(gast, 4, passen_by_match),
            'opponent_set5': _calc_satz_summe(gast, 5, passen_by_match),
            'set_points_home': heim.satzpunkte,
            'set_points_away': gast.satzpunkte,
            'match_points_home': heim.matchpunkte,
            'match_points_away': gast.matchpunkte,
        })

    return result


def _team_display_name(team) -> Optional[str]:
    """Team name convention: number 1 without number, from number 2 on with number."""
    if team is None:
        return None
    return team.verein.name if team.nummer == 1 else f'{team.verein.name} {team.nummer}'


def _team_encounters(team) -> list[dict]:
    """All encounters of `team` in which both Match rows exist and have set points (bulk loaded).

    Each entry: ``own`` / ``other`` Match rows, ``sums`` = [(own, other) | None] per set 1-5
    (None while a set is not completely recorded) and ``points`` = ``_satzpunkte_je_satz`` result.
    Sorted by match day, round and pairing.
    """
    own_keys = set(
        Match.objects.filter(mannschaft=team).values_list('wettkampftag_id', 'nr', 'begegnung')
    )
    if not own_keys:
        return []
    grouped: dict = defaultdict(list)
    for m in Match.objects.filter(
        wettkampftag__veranstaltung_id=team.veranstaltung_id,
        wettkampftag_id__in={k[0] for k in own_keys},
    ).select_related('wettkampftag', 'mannschaft__verein'):
        key = (m.wettkampftag_id, m.nr, m.begegnung)
        if key in own_keys:
            grouped[key].append(m)

    pairs = []
    for rows in grouped.values():
        if len(rows) != 2:
            continue
        own = next((m for m in rows if m.mannschaft_id == team.id), None)
        other = next((m for m in rows if m is not own), None)
        if own is None or other is None or own.satzpunkte is None or other.satzpunkte is None:
            continue
        pairs.append((own, other))
    pairs.sort(key=lambda p: (p[0].wettkampftag.tag, p[0].nr, p[0].begegnung))

    passen_by_match: dict = defaultdict(list)
    for p in Passe.objects.filter(match__in=[m for pair in pairs for m in pair]).only(
        'match_id', 'lfd_nr', 'ringzahl_pfeil1', 'ringzahl_pfeil2'
    ):
        passen_by_match[p.match_id].append(p)

    encounters = []
    for own, other in pairs:
        sums = []
        for satz in range(1, 6):
            a = _calc_satz_summe(own, satz, passen_by_match)
            b = _calc_satz_summe(other, satz, passen_by_match)
            sums.append((a, b) if a is not None and b is not None else None)
        encounters.append({
            'own': own,
            'other': other,
            'sums': sums,
            'points': _satzpunkte_je_satz(own, other, passen_by_match),
        })
    return encounters


def _encounter_finished(own, other) -> bool:
    """A match ends once one side has >= 6 set points; 5:5 is finished as well."""
    return (
        max(own.satzpunkte, other.satzpunkte) >= BEST_MATCH_FINISHED_SET_POINTS
        or own.satzpunkte == other.satzpunkte == 5
    )


def _match_outcome(own, other) -> Optional[str]:
    """W / D / L from the match points; None while undecided (e.g. open knockout shoot-off)."""
    if own.matchpunkte is None or other.matchpunkte is None:
        return None
    if own.matchpunkte > other.matchpunkte:
        return 'W'
    return 'L' if own.matchpunkte < other.matchpunkte else 'D'


def _ring_counts(passen, group_field: Optional[str] = None) -> dict:
    """Published arrows of the (already filtered) Passen counted per ring 0..10, optionally per
    ``group_field`` (e.g. member id). Constant number of queries (one aggregation per arrow).
    Shared by the hit-distribution endpoint (#169) and the set-chance endpoint (#193)."""
    from django.db.models import Count

    result: dict = defaultdict(lambda: [0] * 11)
    for field in ('ringzahl_pfeil1', 'ringzahl_pfeil2'):
        fields = (group_field, field) if group_field else (field,)
        for row in passen.order_by().values(*fields).annotate(n=Count('id')):
            if row[field] in range(11):
                result[row[group_field] if group_field else None][row[field]] += row['n']
    return result


def _pmf(counts: list[int]) -> Optional[list[float]]:
    total = sum(counts)
    return [c / total for c in counts] if total else None


def _convolve(a: list[float], b: list[float]) -> list[float]:
    out = [0.0] * (len(a) + len(b) - 1)
    for i, pa in enumerate(a):
        if pa:
            for j, pb in enumerate(b):
                out[i + j] += pa * pb
    return out


def _side_final_pmf(current: int, penalty: int, arrow_pmfs: list[list[float]]) -> list[float]:
    """Distribution of the final set sum (index = rings; clamped at 0 after penalty points)."""
    dist = [1.0]
    for pmf in arrow_pmfs:
        dist = _convolve(dist, pmf)
    final: dict[int, float] = defaultdict(float)
    for rest, prob in enumerate(dist):
        if prob:
            final[max(0, current + rest - penalty)] += prob
    return [final.get(x, 0.0) for x in range(max(final) + 1)]


def _satzchance_distributions(event_id: int, member_ids: set[int]):
    """Ring distributions: per shooter (None if fewer than SATZCHANCE_MIN_PFEILE published arrows)
    and pooled over the event (None if there is no data at all). Cached; at most 4 queries."""
    from django.core.cache import caches

    cache = caches['public']

    published = [Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN]
    base = Passe.objects.filter(
        ringzahl_pfeil1__isnull=False, ringzahl_pfeil2__isnull=False,
        match__wettkampftag__veranstaltung__phase__in=published,
    )
    keys = {m: f'satzchance:dist:{m}' for m in member_ids}
    cached = cache.get_many(keys.values())
    per_member: dict[int, Optional[list[float]]] = {}
    missing = [m for m in member_ids if keys[m] not in cached]
    for m in member_ids:
        if keys[m] in cached:
            per_member[m] = cached[keys[m]]
    if missing:
        counts = _ring_counts(
            base.filter(mannschaftsmitglied__vereinsmitglied_id__in=missing),
            'mannschaftsmitglied__vereinsmitglied_id',
        )
        fresh = {}
        for m in missing:
            c = counts.get(m, [0] * 11)
            per_member[m] = _pmf(c) if sum(c) >= SATZCHANCE_MIN_PFEILE else None
            fresh[keys[m]] = per_member[m]
        cache.set_many(fresh, SATZCHANCE_SHOOTER_CACHE_SECONDS)
    return per_member, lambda: _satzchance_pool(event_id, base)


def _satzchance_pool(event_id: int, base) -> Optional[list[float]]:
    from django.core.cache import caches

    cache = caches['public']

    key = f'satzchance:pool:{event_id}'
    if key in cache:
        return cache.get(key)
    counts = _ring_counts(base.filter(match__wettkampftag__veranstaltung_id=event_id))
    pmf = _pmf(counts[None]) if None in counts else None
    cache.set(key, pmf, SATZCHANCE_SHOOTER_CACHE_SECONDS)
    return pmf


def _rate(part: int, total: int) -> Optional[float]:
    return round(part / total * 100, 1) if total else None


@api_controller('/public', auth=None, tags=['Public'])
class PublicController:

    @route.get('/ligen', response=list[PublicLigaSchema])
    def list_ligen(self, request):
        return [
            {
                'id': l.id,
                'name': l.name,
                'discipline_name': l.disziplin.name,
                'region_name': l.region.region_name,
                'parent_league_id': l.uebergeordnete_liga_id,
                'logo_url': l.logo.url if l.logo else None,
            }
            for l in Liga.objects.select_related('disziplin', 'region').order_by(
                'region__region_name', 'name'
            )
        ]

    @route.get('/ligen/{liga_id}', response=PublicLigaDetailSchema)
    def get_liga(self, request, liga_id: int):
        l = get_object_or_404(
            Liga.objects.select_related('disziplin', 'region', 'uebergeordnete_liga')
            .prefetch_related('dateien'),
            id=liga_id,
        )

        # Aktuelles Sportjahr aus den Einstellungen
        year_default = str(datetime.date.today().year)
        aktuelles_sportjahr = int(AppSetting.get('aktuelles_sportjahr', year_default))

        # Veranstaltung für das aktuelle Sportjahr suchen (unabhängig von der Phase)
        va = (
            Veranstaltung.objects
            .filter(liga=l, sportjahr=aktuelles_sportjahr)
            .first()
        )

        aktuelle_veranstaltung = None
        if va:
            wtage = list(
                Wettkampftag.objects
                .filter(veranstaltung=va)
                .select_related('ausrichter')
                .order_by('tag')
            )
            aktuelle_veranstaltung = {
                'id': va.id,
                'sport_year': va.sportjahr,
                'phase': va.phase,
                'match_days': [
                    {
                        'id': w.id,
                        'day_number': w.tag,
                        'date': w.datum,
                        'location_name': w.ortsname,
                        'street': w.strasse,
                        'postal_code': w.plz,
                        'location_info': w.ortsinfo,
                        'start_time': w.beginn,
                        'host_name': w.ausrichter.name if w.ausrichter else None,
                    }
                    for w in wtage
                ],
            }

        return {
            'id': l.id,
            'name': l.name,
            'description': l.beschreibung,
            'discipline_name': l.disziplin.name,
            'region_name': l.region.region_name,
            'parent_league_id': l.uebergeordnete_liga_id,
            'parent_league_name': l.uebergeordnete_liga.name if l.uebergeordnete_liga else None,
            'logo_url': l.logo.url if l.logo else None,
            # Issue #25: nie die rohe /media/-URL exponieren, Downloads laufen über
            # /api/ligen/{id}/dateien/{id}/download (siehe wettkampf/api/liga.py).
            'files': [
                {'id': d.id, 'name': d.name, 'is_pdf': d.datei.name.lower().endswith('.pdf')}
                for d in l.dateien.all()
            ],
            'current_event': aktuelle_veranstaltung,
            'mode': l.modus,
        }

    @route.get('/ligen/{liga_id}/bracket', response=PublicBracketSchema)
    def get_bracket(self, request, liga_id: int, event_id: Optional[int] = None):
        from ninja.errors import HttpError
        l = get_object_or_404(Liga, id=liga_id)
        if l.modus != Liga.Modus.KOSYSTEM:
            raise HttpError(409, 'Bracket nur für KO-System-Ligen verfügbar')

        if event_id is not None:
            va = get_object_or_404(Veranstaltung, id=event_id, liga=l, phase__in=[2, 3])
        else:
            year_default = str(datetime.date.today().year)
            aktuelles_sportjahr = int(AppSetting.get('aktuelles_sportjahr', year_default))
            va = (
                Veranstaltung.objects
                .filter(liga=l, sportjahr=aktuelles_sportjahr, phase__in=[2, 3])
                .first()
            )
            if va is None:
                raise HttpError(404, 'Keine aktive Veranstaltung für diese Liga')

        result = assemble_bracket(va)
        return {
            'league_id': liga_id,
            'event_id': va.id,
            'size': result['groesse'],
            'rounds': [
                {
                    'number': r['nr'],
                    'label': r['label'],
                    'is_third_place_round': r['ist_f3_runde'],
                    'matches': [_bracket_match_out(m) for m in r['matches']],
                }
                for r in result['runden']
            ],
        }

    @route.get('/veranstaltungen', response=list[PublicVeranstaltungSchema])
    def list_veranstaltungen(self, request, league_id: int):
        return [
            {'id': v.id, 'sport_year': v.sportjahr, 'phase': v.phase}
            for v in Veranstaltung.objects.filter(
                liga_id=league_id, phase__in=[2, 3]
            ).order_by('-sportjahr')
        ]

    @route.get('/wettkampftage', response=list[PublicWettkampftagSchema])
    def list_wettkampftage(self, request, event_id: int):
        return [
            {'id': w.id, 'day_number': w.tag, 'date': w.datum}
            for w in Wettkampftag.objects.filter(
                veranstaltung_id=event_id
            ).order_by('tag')
        ]

    @route.get('/tabelle/{veranstaltung_id}', response=list[TabellenEintragSchema])
    def get_tabelle_public(self, request, veranstaltung_id: int, before_tag: Optional[int] = None):
        v = get_object_or_404(Veranstaltung, id=veranstaltung_id, phase__in=[2, 3])
        return tabelle_api_out(_get_tabelle(v, before_tag=before_tag))

    @route.get('/mannschaften', response=list[PublicMannschaftSchema])
    def list_mannschaften(self, request, event_id: int):
        va = get_object_or_404(Veranstaltung, id=event_id, phase__in=[2, 3])
        return [
            {'id': m.id, 'name': f'{m.verein.name} {m.nummer}'}
            for m in Mannschaft.objects
            .filter(veranstaltung=va)
            .select_related('verein')
            .order_by('verein__name', 'nummer')
        ]

    @route.get('/statistik/schnitte', response=list[SchuetzeSchnittSchema])
    def get_statistik_schnitte(self, request, event_id: int, team_id: int):
        from django.db.models import Sum, Count, F

        va = get_object_or_404(Veranstaltung, id=event_id, phase__in=[2, 3])
        mannschaft = get_object_or_404(Mannschaft, id=team_id, veranstaltung=va)

        wettkampftage = list(
            Wettkampftag.objects.filter(veranstaltung=va).order_by('tag')
        )
        tag_numbers = [wt.tag for wt in wettkampftage]

        passen_agg = (
            Passe.objects
            .filter(
                match__wettkampftag__veranstaltung=va,
                mannschaftsmitglied__mannschaft=mannschaft,
                ringzahl_pfeil1__isnull=False,
                ringzahl_pfeil2__isnull=False,
            )
            .values(
                'mannschaftsmitglied__vereinsmitglied_id',
                'mannschaftsmitglied__vereinsmitglied__vorname',
                'mannschaftsmitglied__vereinsmitglied__nachname',
                'mannschaftsmitglied__rueckennummer',
                'match__wettkampftag__tag',
            )
            .annotate(
                total=Sum(F('ringzahl_pfeil1') + F('ringzahl_pfeil2')),
                count=Count('id'),
            )
        )

        shooters: dict = {}
        data: dict = {}
        for row in passen_agg:
            vm_id = row['mannschaftsmitglied__vereinsmitglied_id']
            tag = row['match__wettkampftag__tag']
            if vm_id not in shooters:
                shooters[vm_id] = {
                    'name': f"{row['mannschaftsmitglied__vereinsmitglied__vorname']} {row['mannschaftsmitglied__vereinsmitglied__nachname']}",
                    'back_number': row['mannschaftsmitglied__rueckennummer'],
                }
            data[(vm_id, tag)] = (row['total'], row['count'])

        result = []
        for vm_id, info in sorted(shooters.items(), key=lambda x: (x[1]['back_number'] or 999, x[0])):
            tag_schnitte = []
            total_all, count_all = 0, 0
            for tag_nr in tag_numbers:
                if (vm_id, tag_nr) in data:
                    total, count = data[(vm_id, tag_nr)]
                    tag_schnitte.append(round(total / (count * 2), 2))
                    total_all += total
                    count_all += count
                else:
                    tag_schnitte.append(None)
            result.append({
                'member_id': vm_id,
                'name': info['name'],
                'back_number': info['back_number'],
                'day_averages': tag_schnitte,
                'season_average': round(total_all / (count_all * 2), 2) if count_all else None,
            })
        return result

    @route.get('/statistik/schnitte/alle', response=list[SchuetzeSchnittAlleSchema])
    def get_statistik_schnitte_alle(self, request, event_id: int):
        from django.db.models import Sum, Count, F

        va = get_object_or_404(Veranstaltung, id=event_id, phase__in=[2, 3])

        wettkampftage = list(Wettkampftag.objects.filter(veranstaltung=va).order_by('tag'))
        tag_numbers = [wt.tag for wt in wettkampftage]

        passen_agg = (
            Passe.objects
            .filter(
                match__wettkampftag__veranstaltung=va,
                ringzahl_pfeil1__isnull=False,
                ringzahl_pfeil2__isnull=False,
            )
            .values(
                'mannschaftsmitglied__vereinsmitglied_id',
                'mannschaftsmitglied__vereinsmitglied__vorname',
                'mannschaftsmitglied__vereinsmitglied__nachname',
                'mannschaftsmitglied__mannschaft__verein__name',
                'match__wettkampftag__tag',
            )
            .annotate(
                total=Sum(F('ringzahl_pfeil1') + F('ringzahl_pfeil2')),
                count=Count('id'),
            )
        )

        shooters: dict = {}
        data: dict = {}
        for row in passen_agg:
            vm_id = row['mannschaftsmitglied__vereinsmitglied_id']
            tag = row['match__wettkampftag__tag']
            if vm_id not in shooters:
                shooters[vm_id] = {
                    'name': (
                        f"{row['mannschaftsmitglied__vereinsmitglied__vorname']} "
                        f"{row['mannschaftsmitglied__vereinsmitglied__nachname']}"
                    ),
                    'club_name': row['mannschaftsmitglied__mannschaft__verein__name'],
                }
            data[(vm_id, tag)] = (row['total'], row['count'])

        result = []
        for vm_id, info in shooters.items():
            tag_schnitte = []
            total_all, count_all = 0, 0
            for tag_nr in tag_numbers:
                if (vm_id, tag_nr) in data:
                    total, count = data[(vm_id, tag_nr)]
                    tag_schnitte.append(round(total / (count * 2), 2))
                    total_all += total
                    count_all += count
                else:
                    tag_schnitte.append(None)
            result.append({
                'member_id': vm_id,
                'name': info['name'],
                'club_name': info['club_name'],
                'day_averages': tag_schnitte,
                'season_average': round(total_all / (count_all * 2), 2) if count_all else None,
            })

        result.sort(key=lambda x: (x['season_average'] is None, -(x['season_average'] or 0)))
        return result

    @route.get('/statistik/pfeilwerte', response=list[SchuetzePfeilwerteMatchSchema])
    def get_statistik_pfeilwerte(self, request, event_id: int, team_id: int, match_day_id: int):
        va = get_object_or_404(Veranstaltung, id=event_id, phase__in=[2, 3])
        mannschaft = get_object_or_404(Mannschaft, id=team_id, veranstaltung=va)
        wt = get_object_or_404(Wettkampftag, id=match_day_id, veranstaltung=va)

        passen = list(
            Passe.objects
            .filter(
                match__wettkampftag=wt,
                mannschaftsmitglied__mannschaft=mannschaft,
            )
            .select_related('match', 'mannschaftsmitglied__vereinsmitglied')
            .order_by(
                'mannschaftsmitglied__rueckennummer',
                'mannschaftsmitglied__vereinsmitglied_id',
                'match__nr',
                'lfd_nr',
            )
        )

        key_data: dict = {}
        for p in passen:
            vm_id = p.mannschaftsmitglied.vereinsmitglied_id
            match_nr = p.match.nr
            key = (vm_id, match_nr)
            if key not in key_data:
                vm = p.mannschaftsmitglied.vereinsmitglied
                key_data[key] = {
                    'member_id': vm_id,
                    'name': f'{vm.vorname} {vm.nachname}',
                    'back_number': p.mannschaftsmitglied.rueckennummer,
                    'sets': {},
                }
            key_data[key]['sets'][p.lfd_nr] = (p.ringzahl_pfeil1, p.ringzahl_pfeil2)

        result = []
        for (vm_id, match_nr), data in sorted(
                key_data.items(),
                key=lambda x: (x[1]['back_number'] or 999, x[0][0], x[0][1]),
        ):
            saetze_dict = data['sets']
            saetze = []
            total, count = 0, 0
            for i in range(1, 6):
                p1, p2 = saetze_dict.get(i, (None, None))
                saetze.append({'arrow1': p1, 'arrow2': p2})
                if p1 is not None and p2 is not None:
                    total += p1 + p2
                    count += 1
            result.append({
                'member_id': vm_id,
                'name': data['name'],
                'back_number': data['back_number'],
                'match_number': match_nr,
                'sets': saetze,
                'average': round(total / (count * 2), 2) if count else None,
            })
        return result

    @route.get('/matches/{match_id}', response=PublicMatchDetailSchema)
    def get_match_detail(self, request, match_id: int):
        heim = get_object_or_404(
            Match.objects.select_related(
                'mannschaft__verein',
                'wettkampftag__veranstaltung__liga__disziplin',
                'wettkampftag__veranstaltung__liga__region',
            ),
            id=match_id,
        )
        wt = heim.wettkampftag
        liga = wt.veranstaltung.liga

        # Find the partner (gast) match: same (nr, begegnung, wettkampftag), different scheibennummer parity
        gast = (
            Match.objects
            .filter(wettkampftag=wt, nr=heim.nr, begegnung=heim.begegnung)
            .exclude(id=heim.id)
            .select_related('mannschaft__verein')
            .first()
        )
        if not gast:
            from ninja.errors import HttpError
            raise HttpError(404, 'Partner match not found')

        # Ensure heim has odd scheibennummer, gast has even
        if heim.scheibennummer % 2 == 0:
            heim, gast = gast, heim

        def _build_team(match: Match) -> dict:
            passen = list(
                Passe.objects
                .filter(match=match)
                .select_related('mannschaftsmitglied__vereinsmitglied')
                .order_by('mannschaftsmitglied__rueckennummer', 'mannschaftsmitglied__vereinsmitglied_id', 'lfd_nr')
            )

            by_mm: dict = {}
            for p in passen:
                mm = p.mannschaftsmitglied
                vm_id = mm.vereinsmitglied_id
                if vm_id not in by_mm:
                    vm = mm.vereinsmitglied
                    by_mm[vm_id] = {
                        'member_id': vm_id,
                        'name': f'{vm.vorname} {vm.nachname}',
                        'back_number': mm.rueckennummer,
                        'sets': {},
                    }
                by_mm[vm_id]['sets'][p.lfd_nr] = (p.ringzahl_pfeil1, p.ringzahl_pfeil2)

            schuetzen = []
            for vm_id, data in sorted(
                    by_mm.items(),
                    key=lambda x: (x[1]['back_number'] or 999, x[0]),
            ):
                passen_list = []
                total, count = 0, 0
                for i in range(1, 6):
                    p1, p2 = data['sets'].get(i, (None, None))
                    passen_list.append({'arrow1': p1, 'arrow2': p2})
                    if p1 is not None and p2 is not None:
                        total += p1 + p2
                        count += 1
                schuetzen.append({
                    'member_id': vm_id,
                    'name': data['name'],
                    'back_number': data['back_number'],
                    'volleys': passen_list,
                    'average': round(total / (count * 2), 2) if count else None,
                })

            mannschaft_name = None
            if match.mannschaft:
                mannschaft_name = f'{match.mannschaft.verein.name} {match.mannschaft.nummer}'

            saetze = [_calc_satz_summe(match, i, {match.id: passen}) for i in range(1, 6)]

            return {
                'team_id': match.mannschaft_id,
                'team_name': mannschaft_name,
                'target_number': match.scheibennummer,
                'set_points': match.satzpunkte,
                'match_points': match.matchpunkte,
                'sets': saetze,
                'penalty_points': [
                    match.strafpunkte_satz1 or 0,
                    match.strafpunkte_satz2 or 0,
                    match.strafpunkte_satz3 or 0,
                    match.strafpunkte_satz4 or 0,
                    match.strafpunkte_satz5 or 0,
                ],
                'shooters': schuetzen,
            }

        # Neighbouring pairings: one home match (odd target number) per pairing, ordered by
        # (round, pairing) — same order as the results list.
        pairings = sorted(
            (nr, begegnung, match_id)
            for match_id, nr, begegnung, scheibe in Match.objects
            .filter(wettkampftag=wt)
            .values_list('id', 'nr', 'begegnung', 'scheibennummer')
            if scheibe % 2 == 1
        )
        position = next((i for i, p in enumerate(pairings) if p[2] == heim.id), None)
        previous_match_id = pairings[position - 1][2] if position else None
        next_match_id = (
            pairings[position + 1][2] if position is not None and position + 1 < len(pairings) else None
        )

        return {
            'match_id': heim.id,
            'round': heim.nr,
            'pairing': heim.begegnung,
            'previous_match_id': previous_match_id,
            'next_match_id': next_match_id,
            'match_day_id': wt.id,
            'match_day_number': wt.tag,
            'date': wt.datum,
            'league_id': liga.id,
            'league_name': liga.name,
            'home': _build_team(heim),
            'away': _build_team(gast),
        }

    @route.get('/wettkampftage/{wettkampftag_id}/druckdaten/ergebnisliste', response=list[dict[str, Any]])
    def get_ergebnisliste_druckdaten(self, request, wettkampftag_id: int):
        """PDFme-Merge-Daten für die öffentliche Ergebnisliste. Bleibt bewusst ein eigener
        öffentlicher Endpoint (nicht der authentifizierte `DruckdatenScaffoldController`) —
        die Ergebnisliste ist das einzige Dokument, das ohne Login abrufbar sein muss (Issue
        #80, WP7). Gleiches Phase-Gating wie zuvor: nur während/nach dem Wettkampftag."""
        from ninja.errors import HttpError
        from .api.druckvorlage import _ergebnisliste_druckdaten
        wt = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung__liga'), id=wettkampftag_id)
        if wt.veranstaltung.phase not in (Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN):
            raise HttpError(404, 'Not found')
        return _ergebnisliste_druckdaten(wt)

    @route.get('/druckvorlagen/ergebnisliste/standard', response=dict[str, Any])
    def get_ergebnisliste_standard_vorlage(self, request):
        """Liefert die geseedete Standard-Vorlage für die öffentliche Ergebnisliste. Anonyme
        Besucher haben keine eigenen Vorlagen und keine Auswahl-UI — es gibt nur diese eine."""
        from .models import DruckVorlage
        vorlage = get_object_or_404(
            DruckVorlage, dokument_typ='ergebnisliste', ist_standard=True,
        )
        return vorlage.template_json

    # ── Verein-Statistiken ────────────────────────────────────────────────────

    @route.get('/regionen', response=list[PublicRegionSchema])
    def list_regionen_public(self, request, leaf_only: bool = False):
        from vereinsverwaltung.models import Region
        from vereinsverwaltung.utils import compute_volles_kuerzel_map

        regionen = list(Region.objects.all())
        kuerzel_map = compute_volles_kuerzel_map(regionen)
        if leaf_only:
            # Issue #79 — Vereine hängen immer an der untersten Region: Regionen mit
            # Unterregionen ausblenden (all_regions ist bereits geladen, kein Zusatz-Query).
            parent_ids = {r.region_uebergeordnet_id for r in regionen if r.region_uebergeordnet_id}
            regionen = [r for r in regionen if r.id not in parent_ids]
        return [
            {'id': r.id, 'name': r.region_name, 'abbreviation': r.region_kuerzel,
             'parent_id': r.region_uebergeordnet_id,
             'logo_url': r.logo.url if r.logo else None,
             'full_abbreviation': kuerzel_map.get(r.id, '')}
            for r in regionen
        ]

    @route.get('/vereine', response=list[PublicVereinListSchema])
    def list_vereine_public(self, request):
        from vereinsverwaltung.models import Verein
        return [
            {'id': v.id, 'name': v.name, 'region': v.region.region_name,
             'region_id': v.region_id, 'logo_url': v.logo.url if v.logo else None}
            for v in Verein.objects.select_related('region').all()
        ]

    @route.get('/vereine/{verein_id}', response=PublicVereinDetailSchema)
    def get_verein_public(self, request, verein_id: int):
        from vereinsverwaltung.models import Verein
        v = get_object_or_404(
            Verein.objects.select_related('region').prefetch_related(
                'mannschaften__veranstaltung__liga'
            ),
            id=verein_id,
        )
        mannschaften = [
            {
                'id': m.id,
                'number': m.nummer,
                'event': {
                    'id': m.veranstaltung.id,
                    'league_name': m.veranstaltung.liga.name,
                    'season': f'{m.veranstaltung.sportjahr}/{m.veranstaltung.sportjahr + 1}',
                },
            }
            for m in v.mannschaften.all()
            if m.veranstaltung_id is not None
        ]
        return {
            'id': v.id,
            'name': v.name,
            'region': v.region.region_name,
            'region_id': v.region_id,
            'logo_url': v.logo.url if v.logo else None,
            'website': v.website,
            'description': v.description,
            'email': v.email,
            'founded': v.gegruendet,
            'teams': mannschaften,
        }

    @route.get('/mannschaften/{mannschaft_id}', response=PublicMannschaftDetailSchema)
    def get_mannschaft_public(self, request, mannschaft_id: int):
        m = get_object_or_404(
            Mannschaft.objects.select_related(
                'verein', 'veranstaltung__liga'
            ).prefetch_related('mitglieder__vereinsmitglied'),
            id=mannschaft_id,
        )
        veranstaltung = None
        if m.veranstaltung:
            veranstaltung = {
                'id': m.veranstaltung.id,
                'league_id': m.veranstaltung.liga_id,
                'league_name': m.veranstaltung.liga.name,
                'season': f'{m.veranstaltung.sportjahr}/{m.veranstaltung.sportjahr + 1}',
            }
        mitglieder = [
            {
                'id': mm.vereinsmitglied.id,
                'first_name': mm.vereinsmitglied.vorname,
                'last_name': mm.vereinsmitglied.nachname,
                'back_number': mm.rueckennummer,
            }
            for mm in m.mitglieder.all()
        ]
        return {
            'id': m.id,
            'name': str(m),
            'number': m.nummer,
            'description': m.beschreibung,
            'photo_url': m.foto.url if m.foto else None,
            'club': {'id': m.verein.id, 'name': m.verein.name},
            'event': veranstaltung,
            'members': mitglieder,
        }

    @route.get('/vereine/{verein_id}/schuetzen-schnitt', response=VereinSchuetzenSchnittResponseSchema)
    def get_verein_schuetzen_schnitt(self, request, verein_id: int):
        from django.db.models import Sum, Count, F
        from vereinsverwaltung.models import Verein
        get_object_or_404(Verein, id=verein_id)

        rows = list(
            Passe.objects
            .filter(
                mannschaftsmitglied__vereinsmitglied__verein_id=verein_id,
                ringzahl_pfeil1__isnull=False,
                ringzahl_pfeil2__isnull=False,
                match__wettkampftag__veranstaltung__phase__in=[2, 3],
            )
            .values(
                vm_id=F('mannschaftsmitglied__vereinsmitglied_id'),
                vorname=F('mannschaftsmitglied__vereinsmitglied__vorname'),
                nachname=F('mannschaftsmitglied__vereinsmitglied__nachname'),
                disziplin=F('match__wettkampftag__veranstaltung__liga__disziplin__name'),
                sportjahr=F('match__wettkampftag__veranstaltung__sportjahr'),
            )
            .annotate(
                total=Sum(F('ringzahl_pfeil1') + F('ringzahl_pfeil2')),
                cnt=Count('id'),
            )
            .order_by('nachname', 'vorname', 'disziplin', 'sportjahr')
        )

        by_vm_disziplin: dict = {}
        all_sportjahre: set = set()
        for row in rows:
            sj = row['sportjahr']
            if sj is None:
                continue
            all_sportjahre.add(sj)
            schnitt = round(row['total'] / (row['cnt'] * 2), 2)
            key = (row['vm_id'], row['disziplin'])
            if key not in by_vm_disziplin:
                by_vm_disziplin[key] = {
                    'member_id': row['vm_id'],
                    'name': f"{row['vorname']} {row['nachname']}",
                    'discipline_name': row['disziplin'],
                    'averages': {},
                }
            by_vm_disziplin[key]['averages'][sj] = schnitt

        return {
            'sport_years': sorted(all_sportjahre),
            'shooters': sorted(
                by_vm_disziplin.values(), key=lambda s: (s['name'], s['discipline_name'])
            ),
        }

    @route.get('/vereine/{verein_id}/tabellenverlauf', response=list[VereinTabellenverlaufLigaSchema])
    def get_verein_tabellenverlauf(self, request, verein_id: int):
        from vereinsverwaltung.models import Verein
        get_object_or_404(Verein, id=verein_id)

        mannschaften = list(
            Mannschaft.objects
            .filter(
                verein_id=verein_id,
                veranstaltung__isnull=False,
                veranstaltung__phase__in=[2, 3],
            )
            .select_related('veranstaltung__liga')
            .order_by('veranstaltung__liga_id', 'veranstaltung__sportjahr')
        )

        # Wettkampftage mit mindestens einem gewerteten Match
        wtage_with_results = set(
            Match.objects
            .filter(
                wettkampftag__veranstaltung__mannschaften__verein_id=verein_id,
                wettkampftag__veranstaltung__phase__in=[2, 3],
                matchpunkte__isnull=False,
            )
            .values_list('wettkampftag_id', flat=True)
            .distinct()
        )

        # Wettkampftage mit Ergebnissen aller betroffenen Veranstaltungen in EINER Query (Issue #103)
        wtage_je_va: dict[int, list] = defaultdict(list)
        for wt in (
                Wettkampftag.objects
                .filter(veranstaltung_id__in={m.veranstaltung_id for m in mannschaften}, id__in=wtage_with_results)
                .order_by('tag')
        ):
            wtage_je_va[wt.veranstaltung_id].append(wt)

        punkte_je_va: dict[int, list] = {}
        by_liga: dict = {}
        for m in mannschaften:
            va = m.veranstaltung
            liga = va.liga
            liga_id = liga.id

            if liga_id not in by_liga:
                by_liga[liga_id] = {'league_id': liga_id, 'league_name': liga.name, 'series': {}}

            sj = va.sportjahr
            # Pro Veranstaltung werden Matches/Passen einmal geladen; der Stand nach jedem Tag wird aus
            # diesen Daten berechnet (vorher: komplette Tabelle je Wettkampftag neu aus der DB).
            # Hat der Verein zwei Mannschaften in derselben Veranstaltung, gilt dasselbe Ergebnis.
            if va.id not in punkte_je_va:
                punkte_je_va[va.id] = []
                wtage = wtage_je_va.get(va.id, [])
                if wtage:
                    daten = _lade_tabellen_daten(va)
                    for wt in wtage:
                        for entry in _berechne_tabelle(daten, before_tag=wt.tag + 1):
                            if entry['verein_id'] == verein_id:
                                punkte_je_va[va.id].append({'day_number': wt.tag, 'rank': entry['position']})
                                break
            punkte = punkte_je_va[va.id]

            if punkte:
                by_liga[liga_id]['series'][sj] = {
                    'sport_year': sj,
                    'label': f'{sj}/{sj + 1}',
                    'points': punkte,
                }

        result = []
        for liga_data in by_liga.values():
            series = sorted(liga_data['series'].values(), key=lambda s: s['sport_year'])
            if series:
                result.append({
                    'league_id': liga_data['league_id'],
                    'league_name': liga_data['league_name'],
                    'series': series,
                })
        return result

    @route.get('/ergebnisse/{wettkampftag_id}', response=list[BegegnungErgebnisSchema])
    def get_ergebnisse(self, request, wettkampftag_id: int):
        wt = get_object_or_404(Wettkampftag, id=wettkampftag_id)
        return build_ergebnisse(wt)

    @route.get('/schuetzen/{mitglied_id}', response=PublicSchuetzeDetailSchema, auth=None)
    def get_schuetze_public(self, request, mitglied_id: int):
        from django.db.models import Sum, Count, F
        from vereinsverwaltung.models import Vereinsmitglied

        mitglied = get_object_or_404(
            Vereinsmitglied.objects.select_related('verein'),
            id=mitglied_id,
        )

        passen_agg = (
            Passe.objects
            .filter(
                mannschaftsmitglied__vereinsmitglied=mitglied,
                ringzahl_pfeil1__isnull=False,
                ringzahl_pfeil2__isnull=False,
            )
            .values(
                'match__wettkampftag__veranstaltung__id',
                'match__wettkampftag__veranstaltung__sportjahr',
                'match__wettkampftag__veranstaltung__liga__name',
            )
            .annotate(
                total=Sum(F('ringzahl_pfeil1') + F('ringzahl_pfeil2')),
                count=Count('id'),
            )
            .order_by('-match__wettkampftag__veranstaltung__sportjahr')
        )

        statistiken = []
        for row in passen_agg:
            sportjahr = row['match__wettkampftag__veranstaltung__sportjahr']
            total = row['total']
            count = row['count']
            statistiken.append({
                'event_id': row['match__wettkampftag__veranstaltung__id'],
                'league_name': row['match__wettkampftag__veranstaltung__liga__name'],
                'season': f'{sportjahr}/{sportjahr + 1}',
                'average': round(total / (count * 2), 2) if count else None,
            })

        return {
            'id': mitglied.id,
            'first_name': mitglied.vorname,
            'last_name': mitglied.nachname,
            'bio': mitglied.bio,
            'photo_url': request.build_absolute_uri(mitglied.foto.url) if mitglied.foto else None,
            'club': {'id': mitglied.verein.id, 'name': mitglied.verein.name},
            'statistics': statistiken,
        }

    @route.get(
        '/shooters/{member_id}/hit-distribution',
        response=PublicShooterHitDistributionSchema,
        auth=None,
    )
    def get_shooter_hit_distribution(self, request, member_id: int, event_id: Optional[int] = None):
        from vereinsverwaltung.models import Vereinsmitglied

        mitglied = get_object_or_404(Vereinsmitglied, id=member_id)

        passen = Passe.objects.filter(
            mannschaftsmitglied__vereinsmitglied=mitglied,
            ringzahl_pfeil1__isnull=False,
            ringzahl_pfeil2__isnull=False,
        )
        if event_id is not None:
            event = get_object_or_404(
                Veranstaltung,
                id=event_id,
                phase__in=[Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN],
            )
            passen = passen.filter(match__wettkampftag__veranstaltung=event)
            if not passen.exists():
                raise Http404('Shooter has no scores in this event.')
        else:
            passen = passen.filter(
                match__wettkampftag__veranstaltung__phase__in=[
                    Veranstaltung.Phase.LAUFEND,
                    Veranstaltung.Phase.ABGESCHLOSSEN,
                ]
            )

        counts = dict(enumerate(_ring_counts(passen).get(None, [0] * 11)))

        total = sum(counts.values())
        return {
            'event_id': event_id,
            'arrow_count': total,
            'distribution': [
                {
                    'ring': ring,
                    'count': counts[ring],
                    'share': round(counts[ring] / total * 100, 1) if total else 0.0,
                }
                for ring in range(11)
            ],
        }

    @route.get(
        '/shooters/{member_id}/consistency',
        response=PublicShooterConsistencySchema,
        auth=None,
    )
    def get_shooter_consistency(self, request, member_id: int, event_id: Optional[int] = None):
        import statistics
        from vereinsverwaltung.models import Vereinsmitglied

        mitglied = get_object_or_404(Vereinsmitglied, id=member_id)

        passen = Passe.objects.filter(
            mannschaftsmitglied__vereinsmitglied=mitglied,
            ringzahl_pfeil1__isnull=False,
            ringzahl_pfeil2__isnull=False,
        )
        if event_id is not None:
            event = get_object_or_404(
                Veranstaltung,
                id=event_id,
                phase__in=[Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN],
            )
            passen = passen.filter(match__wettkampftag__veranstaltung=event)
            if not passen.exists():
                raise Http404('Shooter has no scores in this event.')
        else:
            passen = passen.filter(
                match__wettkampftag__veranstaltung__phase__in=[
                    Veranstaltung.Phase.LAUFEND,
                    Veranstaltung.Phase.ABGESCHLOSSEN,
                ]
            )

        rows = list(passen.values_list('ringzahl_pfeil1', 'ringzahl_pfeil2'))
        count = len(rows)
        result = {
            'event_id': event_id,
            'pass_count': count,
            'enough_data': count >= CONSISTENCY_MIN_PASSES,
            'set': None,
            'arrow': None,
            'variation_coefficient': None,
            'rating': None,
        }
        if not rows:
            return result

        sums = [a + b for a, b in rows]
        arrows = [v for row in rows for v in row]
        # Population standard deviation (pstdev): the shooter's passes are the full
        # population of interest, not a sample of a larger one.
        set_avg = statistics.fmean(sums)
        set_std = statistics.pstdev(sums)
        result['set'] = {
            'average': round(set_avg, 2),
            'std_dev': round(set_std, 2),
            'min': min(sums),
            'max': max(sums),
            'median': statistics.median(sums),
        }
        result['arrow'] = {
            'average': round(statistics.fmean(arrows), 2),
            'std_dev': round(statistics.pstdev(arrows), 2),
        }
        if set_avg > 0:
            cv = set_std / set_avg * 100
            result['variation_coefficient'] = round(cv, 1)
            if result['enough_data']:
                if cv < CONSISTENCY_VERY_CONSISTENT_BELOW:
                    result['rating'] = 'very_consistent'
                elif cv < CONSISTENCY_CONSISTENT_BELOW:
                    result['rating'] = 'consistent'
                else:
                    result['rating'] = 'fluctuating'
        return result

    @route.get(
        '/shooters/{member_id}/form-curve',
        response=PublicShooterFormCurveSchema,
        auth=None,
    )
    def get_shooter_form_curve(self, request, member_id: int, event_id: int):
        from django.db.models import Count, F, Sum
        from vereinsverwaltung.models import Vereinsmitglied

        mitglied = get_object_or_404(Vereinsmitglied, id=member_id)
        event = get_object_or_404(
            Veranstaltung,
            id=event_id,
            phase__in=[Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN],
        )

        rows = list(
            Passe.objects.filter(
                mannschaftsmitglied__vereinsmitglied=mitglied,
                match__wettkampftag__veranstaltung=event,
                ringzahl_pfeil1__isnull=False,
                ringzahl_pfeil2__isnull=False,
            )
            .values(
                'match__wettkampftag_id',
                'match__wettkampftag__tag',
                'match__wettkampftag__datum',
            )
            .annotate(total=Sum(F('ringzahl_pfeil1') + F('ringzahl_pfeil2')), count=Count('id'))
            .order_by('match__wettkampftag__tag')
        )
        if not rows:
            raise Http404('Shooter has no scores in this event.')

        days = []
        for i, row in enumerate(rows):
            window = rows[max(0, i - 2):i + 1]
            window_total = sum(r['total'] for r in window)
            window_count = sum(r['count'] for r in window)
            days.append({
                'match_day_id': row['match__wettkampftag_id'],
                'day_number': row['match__wettkampftag__tag'],
                'date': row['match__wettkampftag__datum'],
                'pass_count': row['count'],
                'average': round(row['total'] / (row['count'] * 2), 2),
                'moving_average': round(window_total / (window_count * 2), 2),
            })

        total_all = sum(r['total'] for r in rows)
        count_all = sum(r['count'] for r in rows)
        return {
            'event_id': event.id,
            'season': f'{event.sportjahr}/{event.sportjahr + 1}',
            'season_average': round(total_all / (count_all * 2), 2),
            'days': days,
        }

    @route.get('/teams/{team_id}/record', response=PublicTeamRecordSchema, auth=None)
    def get_team_record(self, request, team_id: int):
        team = get_object_or_404(
            Mannschaft,
            id=team_id,
            veranstaltung__phase__in=[Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN],
        )

        own_keys = set(
            Match.objects.filter(mannschaft=team).values_list('wettkampftag_id', 'nr', 'begegnung')
        )
        grouped: dict = defaultdict(list)
        if own_keys:
            for m in Match.objects.filter(
                wettkampftag__veranstaltung_id=team.veranstaltung_id,
                wettkampftag_id__in={k[0] for k in own_keys},
            ):
                key = (m.wettkampftag_id, m.nr, m.begegnung)
                if key in own_keys:
                    grouped[key].append(m)

        passen_by_match: dict = defaultdict(list)
        pairs = []
        for rows in grouped.values():
            if len(rows) != 2:
                continue
            own = next((m for m in rows if m.mannschaft_id == team.id), None)
            other = next((m for m in rows if m is not own), None)
            if own is None or other is None or own.satzpunkte is None or other.satzpunkte is None:
                continue
            pairs.append((own, other))
        for p in Passe.objects.filter(
            match__in=[m for pair in pairs for m in pair]
        ).only('match_id', 'lfd_nr', 'ringzahl_pfeil1', 'ringzahl_pfeil2'):
            passen_by_match[p.match_id].append(p)

        wins = draws = losses = 0
        sets_won = sets_drawn = sets_lost = 0
        points_for = points_against = 0
        for own, other in pairs:
            points_for += own.satzpunkte
            points_against += other.satzpunkte
            # Open shoot-off (matchpunkte None) is not a result yet, its sets still count below.
            if own.matchpunkte is not None and other.matchpunkte is not None:
                if own.matchpunkte > other.matchpunkte:
                    wins += 1
                elif own.matchpunkte < other.matchpunkte:
                    losses += 1
                else:
                    draws += 1
            for sp in _satzpunkte_je_satz(own, other, passen_by_match):
                if sp == (2, 0):
                    sets_won += 1
                elif sp == (1, 1):
                    sets_drawn += 1
                elif sp == (0, 2):
                    sets_lost += 1

        counted_sets = sets_won + sets_drawn + sets_lost
        points_total = points_for + points_against
        return {
            'team_id': team.id,
            'encounters': wins + draws + losses,
            'wins': wins,
            'draws': draws,
            'losses': losses,
            'sets_won': sets_won,
            'sets_drawn': sets_drawn,
            'sets_lost': sets_lost,
            'set_win_share': round(sets_won / counted_sets * 100, 1) if counted_sets else None,
            'set_points_for': points_for,
            'set_points_against': points_against,
            'set_point_quota': round(points_for / points_total * 100, 1) if points_total else None,
        }

    @route.get('/teams/{team_id}/comparison', response=PublicTeamComparisonSchema, auth=None)
    def get_team_comparison(self, request, team_id: int, opponent_id: int):
        from ninja.errors import HttpError

        public_phases = [Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN]
        team = get_object_or_404(
            Mannschaft.objects.select_related('verein'),
            id=team_id,
            veranstaltung__phase__in=public_phases,
        )
        if opponent_id == team.id:
            raise HttpError(400, 'A team cannot be compared with itself.')
        opponent = get_object_or_404(
            Mannschaft.objects.select_related('verein'),
            id=opponent_id,
            veranstaltung_id=team.veranstaltung_id,
        )

        def team_name(t):
            return t.verein.name if t.nummer == 1 else f'{t.verein.name} {t.nummer}'

        grouped: dict = defaultdict(list)
        for m in Match.objects.filter(
            wettkampftag__veranstaltung_id=team.veranstaltung_id,
            mannschaft_id__in=[team.id, opponent.id],
        ).select_related('wettkampftag'):
            grouped[(m.wettkampftag_id, m.nr, m.begegnung)].append(m)

        # Only encounters in which exactly these two teams meet (two rows, one per team).
        pairs = []
        for rows in grouped.values():
            if len(rows) != 2:
                continue
            own = next((m for m in rows if m.mannschaft_id == team.id), None)
            other = next((m for m in rows if m.mannschaft_id == opponent.id), None)
            if own is None or other is None:
                continue
            pairs.append((own, other))
        pairs.sort(key=lambda p: (p[0].wettkampftag.tag, p[0].nr, p[0].begegnung))

        wins = draws = losses = 0
        points_for = points_against = 0
        encounters = []
        for own, other in pairs:
            played = own.satzpunkte is not None and other.satzpunkte is not None
            if played:
                points_for += own.satzpunkte
                points_against += other.satzpunkte
                # Open shoot-off (matchpunkte None) does not count towards the balance yet.
                if own.matchpunkte is not None and other.matchpunkte is not None:
                    if own.matchpunkte > other.matchpunkte:
                        wins += 1
                    elif own.matchpunkte < other.matchpunkte:
                        losses += 1
                    else:
                        draws += 1
            home = own if own.scheibennummer % 2 == 1 else other
            encounters.append({
                'match_id': home.id,
                'match_day_id': own.wettkampftag_id,
                'match_day_number': own.wettkampftag.tag,
                'date': own.wettkampftag.datum,
                'set_points_for': own.satzpunkte if played else None,
                'set_points_against': other.satzpunkte if played else None,
                'match_points_for': own.matchpunkte if played else None,
                'match_points_against': other.matchpunkte if played else None,
            })

        return {
            'team': {'id': team.id, 'name': team_name(team)},
            'opponent': {'id': opponent.id, 'name': team_name(opponent)},
            'wins': wins,
            'draws': draws,
            'losses': losses,
            'set_points_for': points_for,
            'set_points_against': points_against,
            'encounters': encounters,
        }

    @route.get('/teams/{team_id}/result-profile', response=PublicTeamResultProfileSchema, auth=None)
    def get_team_result_profile(self, request, team_id: int):
        import statistics

        team = get_object_or_404(
            Mannschaft,
            id=team_id,
            veranstaltung__phase__in=[Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN],
        )

        own_keys = set(
            Match.objects.filter(mannschaft=team).values_list('wettkampftag_id', 'nr', 'begegnung')
        )
        grouped: dict = defaultdict(list)
        if own_keys:
            for m in Match.objects.filter(
                wettkampftag__veranstaltung_id=team.veranstaltung_id,
                wettkampftag_id__in={k[0] for k in own_keys},
            ).select_related('wettkampftag', 'mannschaft__verein'):
                key = (m.wettkampftag_id, m.nr, m.begegnung)
                if key in own_keys:
                    grouped[key].append(m)

        pairs = []
        for rows in grouped.values():
            if len(rows) != 2:
                continue
            own = next((m for m in rows if m.mannschaft_id == team.id), None)
            other = next((m for m in rows if m is not own), None)
            if own is None or other is None or own.satzpunkte is None or other.satzpunkte is None:
                continue
            pairs.append((own, other))
        # chronological order → ties for best/worst resolve to the earliest match day
        pairs.sort(key=lambda p: (p[0].wettkampftag.tag, p[0].nr, p[0].begegnung))

        passen_by_match: dict = defaultdict(list)
        for p in Passe.objects.filter(match__in=[own for own, _ in pairs]).only(
            'match_id', 'lfd_nr', 'ringzahl_pfeil1', 'ringzahl_pfeil2'
        ):
            passen_by_match[p.match_id].append(p)

        def opponent_name(m):
            t = m.mannschaft
            if t is None:
                return None
            return t.verein.name if t.nummer == 1 else f'{t.verein.name} {t.nummer}'

        results = []  # (rings, set_number, own, other)
        for own, other in pairs:
            for satz in range(1, 6):
                rings = _calc_satz_summe(own, satz, passen_by_match)
                if rings is not None:
                    results.append((rings, satz, own, other))

        def out(entry):
            rings, satz, own, other = entry
            home = own if own.scheibennummer % 2 == 1 else other
            return {
                'rings': rings,
                'set_number': satz,
                'match_day_id': own.wettkampftag_id,
                'match_day_number': own.wettkampftag.tag,
                'date': own.wettkampftag.datum,
                'opponent_name': opponent_name(other),
                'match_id': home.id,
            }

        count = len(results)
        result = {
            'team_id': team.id,
            'set_count': count,
            'enough_data': count >= PROFILE_MIN_SETS,
            'average': None,
            'std_dev': None,
            'variation_coefficient': None,
            'rating': None,
            'best': None,
            'worst': None,
        }
        if not results:
            return result

        values = [r[0] for r in results]
        mean = statistics.fmean(values)
        # Population standard deviation: all played sets of the season are the population.
        std = statistics.pstdev(values)
        result['average'] = round(mean, 2)
        result['std_dev'] = round(std, 2)
        # max()/min() return the first extreme in iteration order = earliest match day.
        result['best'] = out(max(results, key=lambda r: r[0]))
        result['worst'] = out(min(results, key=lambda r: r[0]))
        if mean > 0:
            cv = std / mean * 100
            result['variation_coefficient'] = round(cv, 1)
            if result['enough_data']:
                if cv < PROFILE_VERY_CONSISTENT_BELOW:
                    result['rating'] = 'very_consistent'
                elif cv < PROFILE_CONSISTENT_BELOW:
                    result['rating'] = 'consistent'
                else:
                    result['rating'] = 'fluctuating'
        return result

    @route.get(
        '/shooters/{member_id}/personal-bests',
        response=PublicShooterPersonalBestsSchema,
        auth=None,
    )
    def get_shooter_personal_bests(self, request, member_id: int, event_id: Optional[int] = None):
        from vereinsverwaltung.models import Vereinsmitglied

        mitglied = get_object_or_404(Vereinsmitglied, id=member_id)

        passen_qs = Passe.objects.filter(
            mannschaftsmitglied__vereinsmitglied=mitglied,
            ringzahl_pfeil1__isnull=False,
            ringzahl_pfeil2__isnull=False,
        )
        if event_id is not None:
            event = get_object_or_404(
                Veranstaltung,
                id=event_id,
                phase__in=[Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN],
            )
            passen_qs = passen_qs.filter(match__wettkampftag__veranstaltung=event)
            if not passen_qs.exists():
                raise Http404('Shooter has no scores in this event.')
        else:
            passen_qs = passen_qs.filter(
                match__wettkampftag__veranstaltung__phase__in=[
                    Veranstaltung.Phase.LAUFEND,
                    Veranstaltung.Phase.ABGESCHLOSSEN,
                ]
            )

        passen = list(
            passen_qs.select_related(
                'match__wettkampftag__veranstaltung', 'match__mannschaft__verein'
            )
        )
        result = {'event_id': event_id, 'best_set': None, 'best_match': None}
        if not passen:
            return result

        # Partner row of every involved Begegnung, loaded in bulk (no N+1).
        day_ids = {p.match.wettkampftag_id for p in passen}
        by_key: dict = defaultdict(list)
        for m in Match.objects.filter(wettkampftag_id__in=day_ids).select_related('mannschaft__verein'):
            by_key[(m.wettkampftag_id, m.nr, m.begegnung)].append(m)

        def partner_of(match):
            rows = by_key.get((match.wettkampftag_id, match.nr, match.begegnung), [])
            if len(rows) != 2:
                return None
            return next((m for m in rows if m.id != match.id), None)

        def context(match):
            partner = partner_of(match)
            home = match
            opponent = None
            if partner is not None:
                home = match if match.scheibennummer % 2 == 1 else partner
                t = partner.mannschaft
                if t is not None:
                    opponent = t.verein.name if t.nummer == 1 else f'{t.verein.name} {t.nummer}'
            day = match.wettkampftag
            return {
                'league_id': day.veranstaltung.liga_id,
                'match_day_id': day.id,
                'match_day_number': day.tag,
                'date': day.datum,
                'season': f'{day.veranstaltung.sportjahr}/{day.veranstaltung.sportjahr + 1}',
                'opponent_name': opponent,
                'match_id': home.id,
            }

        # Best set: highest ring sum; ties → earliest date, then lower set number.
        best = min(
            passen,
            key=lambda p: (
                -(p.ringzahl_pfeil1 + p.ringzahl_pfeil2),
                p.match.wettkampftag.datum,
                p.match.wettkampftag.tag,
                p.lfd_nr,
            ),
        )
        result['best_set'] = {
            'rings': best.ringzahl_pfeil1 + best.ringzahl_pfeil2,
            'set_number': best.lfd_nr,
            **context(best.match),
        }

        # Best match: average per arrow (matches have 3-5 sets), finished encounters only.
        per_match: dict = {}
        for p in passen:
            entry = per_match.setdefault(p.match_id, {'match': p.match, 'rings': 0, 'passes': 0})
            entry['rings'] += p.ringzahl_pfeil1 + p.ringzahl_pfeil2
            entry['passes'] += 1

        def finished(match):
            partner = partner_of(match)
            if partner is None or match.satzpunkte is None or partner.satzpunkte is None:
                return False
            return (
                max(match.satzpunkte, partner.satzpunkte) >= BEST_MATCH_FINISHED_SET_POINTS
                or match.satzpunkte == partner.satzpunkte == 5
            )

        candidates = [e for e in per_match.values() if finished(e['match'])]
        if candidates:
            top = min(
                candidates,
                key=lambda e: (
                    -(e['rings'] / (2 * e['passes'])),
                    -e['passes'],  # tie: more arrows
                    e['match'].wettkampftag.datum,
                    e['match'].wettkampftag.tag,
                ),
            )
            result['best_match'] = {
                'average': round(top['rings'] / (2 * top['passes']), 2),
                'rings': top['rings'],
                'arrow_count': top['passes'] * 2,
                'pass_count': top['passes'],
                **context(top['match']),
            }
        return result

    @route.get(
        '/shooters/{member_id}/set-progression',
        response=PublicShooterSetProgressionSchema,
        auth=None,
    )
    def get_shooter_set_progression(self, request, member_id: int, event_id: Optional[int] = None):
        from django.db.models import Count, F, Sum
        from vereinsverwaltung.models import Vereinsmitglied

        mitglied = get_object_or_404(Vereinsmitglied, id=member_id)

        passen = Passe.objects.filter(
            mannschaftsmitglied__vereinsmitglied=mitglied,
            ringzahl_pfeil1__isnull=False,
            ringzahl_pfeil2__isnull=False,
        )
        if event_id is not None:
            event = get_object_or_404(
                Veranstaltung,
                id=event_id,
                phase__in=[Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN],
            )
            passen = passen.filter(match__wettkampftag__veranstaltung=event)
            if not passen.exists():
                raise Http404('Shooter has no scores in this event.')
        else:
            passen = passen.filter(
                match__wettkampftag__veranstaltung__phase__in=[
                    Veranstaltung.Phase.LAUFEND,
                    Veranstaltung.Phase.ABGESCHLOSSEN,
                ]
            )

        agg = {
            row['lfd_nr']: row
            for row in passen.values('lfd_nr').annotate(
                total=Sum(F('ringzahl_pfeil1') + F('ringzahl_pfeil2')), count=Count('id')
            )
        }
        sets = []
        grand_total = grand_count = 0
        for nr in range(1, 6):
            row = agg.get(nr)
            count = row['count'] if row else 0
            total = row['total'] if row else 0
            grand_total += total
            grand_count += count
            sets.append({
                'set_number': nr,
                'pass_count': count,
                'average': round(total / (count * 2), 2) if count else None,
            })
        return {
            'event_id': event_id,
            'overall_average': round(grand_total / (grand_count * 2), 2) if grand_count else None,
            'sets': sets,
        }

    @route.get('/teams/{team_id}/standings-history', response=PublicTeamStandingsHistorySchema, auth=None)
    def get_team_standings_history(self, request, team_id: int):
        team = get_object_or_404(
            Mannschaft.objects.select_related('veranstaltung'),
            id=team_id,
            veranstaltung__phase__in=[Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN],
        )
        va = team.veranstaltung

        # Same mechanism as get_verein_tabellenverlauf: load once, compute the standing after every
        # scored match day from the in-memory data (query count independent of the number of days).
        daten = _lade_tabellen_daten(va)
        names = {
            m.id: m.verein.name if m.nummer == 1 else f'{m.verein.name} {m.nummer}'
            for m in daten.mannschaften
        }

        days: dict = {}  # match day id → Wettkampftag, only days with scored matches
        pairs_by_day: dict = defaultdict(lambda: defaultdict(list))
        for m in daten.matches:  # already restricted to scored matches (matchpunkte not null)
            days[m.wettkampftag_id] = m.wettkampftag
            pairs_by_day[m.wettkampftag_id][(m.nr, m.begegnung)].append(m)

        def day_encounters(day_id):
            """All scored encounters of the team on one match day (a team plays several per day)."""
            own_pairs = []
            for (nr, beg), rows in pairs_by_day[day_id].items():
                if len(rows) != 2:
                    continue
                own = next((r for r in rows if r.mannschaft_id == team.id), None)
                other = next((r for r in rows if r is not own), None)
                if own is not None and other is not None:
                    own_pairs.append((nr, beg, own, other))
            items = []
            for nr, _beg, own, other in sorted(own_pairs, key=lambda p: (p[0], p[1])):
                home = own if own.scheibennummer % 2 == 1 else other
                outcome = None
                if own.matchpunkte is not None and other.matchpunkte is not None:
                    outcome = 'W' if own.matchpunkte > other.matchpunkte else (
                        'L' if own.matchpunkte < other.matchpunkte else 'D'
                    )
                items.append({
                    'round': nr,
                    'opponent_name': names.get(other.mannschaft_id),
                    'match_id': home.id,
                    'set_points_for': own.satzpunkte,
                    'set_points_against': other.satzpunkte,
                    'match_points_for': own.matchpunkte,
                    'match_points_against': other.matchpunkte,
                    'outcome': outcome,
                })
            return items

        result_days = []
        for day_id, day in sorted(days.items(), key=lambda kv: kv[1].tag):
            entry = next(
                (e for e in _berechne_tabelle(daten, before_tag=day.tag + 1) if e['mannschaft_id'] == team.id),
                None,
            )
            if entry is None:
                continue
            encounters = day_encounters(day_id)
            result_days.append({
                'match_day_id': day_id,
                'day_number': day.tag,
                'date': day.datum,
                'rank': entry['position'],
                'match_points': entry['matchpunkte'],
                'set_points_net': entry['satzpunkte_netto'],
                'has_advantage': entry['hat_vorteil'],
                'day_match_points': sum(e['match_points_for'] or 0 for e in encounters),
                'day_set_points_for': sum(e['set_points_for'] or 0 for e in encounters),
                'day_set_points_against': sum(e['set_points_against'] or 0 for e in encounters),
                'day_wins': sum(1 for e in encounters if e['outcome'] == 'W'),
                'day_draws': sum(1 for e in encounters if e['outcome'] == 'D'),
                'day_losses': sum(1 for e in encounters if e['outcome'] == 'L'),
                'encounters': encounters,
            })

        return {
            'team_id': team.id,
            'season': f'{va.sportjahr}/{va.sportjahr + 1}',
            'team_count': len(daten.mannschaften),
            'days': result_days,
        }

    @route.get('/teams/{team_id}/close-results', response=PublicTeamCloseResultsSchema, auth=None)
    def get_team_close_results(
        self,
        request,
        team_id: int,
        set_rings: int = CLOSE_SET_RINGS_DEFAULT,
        match_set_points: int = CLOSE_MATCH_SET_POINTS_DEFAULT,
    ):
        from ninja.errors import HttpError

        if set_rings not in CLOSE_SET_RINGS_OPTIONS:
            raise HttpError(422, f'set_rings must be one of {list(CLOSE_SET_RINGS_OPTIONS)}.')
        if match_set_points not in CLOSE_MATCH_SET_POINTS_OPTIONS:
            raise HttpError(
                422, f'match_set_points must be one of {list(CLOSE_MATCH_SET_POINTS_OPTIONS)}.'
            )
        team = get_object_or_404(
            Mannschaft,
            id=team_id,
            veranstaltung__phase__in=[Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN],
        )

        sets = {'won': 0, 'drawn': 0, 'lost': 0}
        matches = {'won': 0, 'drawn': 0, 'lost': 0}
        for enc in _team_encounters(team):
            own, other = enc['own'], enc['other']
            for sums, points in zip(enc['sums'], enc['points']):
                if sums is None or points is None:
                    continue
                if abs(sums[0] - sums[1]) > set_rings:
                    continue
                # outcome rule of _satzpunkte_je_satz: 1:1 only if both > 0, (0, 0) is not counted
                if points == (2, 0):
                    sets['won'] += 1
                elif points == (0, 2):
                    sets['lost'] += 1
                elif points == (1, 1):
                    sets['drawn'] += 1
            if _encounter_finished(own, other) and abs(own.satzpunkte - other.satzpunkte) <= match_set_points:
                outcome = _match_outcome(own, other)
                if outcome == 'W':
                    matches['won'] += 1
                elif outcome == 'L':
                    matches['lost'] += 1
                elif outcome == 'D':
                    matches['drawn'] += 1

        def out(c):
            total = c['won'] + c['drawn'] + c['lost']
            return {**c, 'total': total, 'win_rate': _rate(c['won'], total)}

        return {
            'team_id': team.id,
            'set_rings': set_rings,
            'match_set_points': match_set_points,
            'sets': out(sets),
            'matches': out(matches),
        }

    @route.get('/teams/{team_id}/comeback', response=PublicTeamComebackSchema, auth=None)
    def get_team_comeback(self, request, team_id: int, deficit: int = COMEBACK_DEFICIT_DEFAULT):
        from ninja.errors import HttpError

        if deficit not in COMEBACK_DEFICIT_OPTIONS:
            raise HttpError(422, f'deficit must be one of {list(COMEBACK_DEFICIT_OPTIONS)}.')
        team = get_object_or_404(
            Mannschaft,
            id=team_id,
            veranstaltung__phase__in=[Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN],
        )

        trailed = {'W': 0, 'D': 0, 'L': 0}
        led_total = led_surrendered = 0
        listed = []
        for enc in _team_encounters(team):
            own, other = enc['own'], enc['other']
            outcome = _match_outcome(own, other)
            if outcome is None or not _encounter_finished(own, other):
                continue  # unfinished or undecided (open shoot-off) encounters are not counted

            # running set points after each completed set (stop at the first incomplete set)
            progression = []
            a = b = 0
            for points in enc['points']:
                if points is None:
                    break
                a += points[0]
                b += points[1]
                progression.append([a, b])
            did_trail = any(pb - pa >= deficit for pa, pb in progression)
            did_lead = any(pa - pb >= deficit for pa, pb in progression)

            home = own if own.scheibennummer % 2 == 1 else other
            day = own.wettkampftag
            base = {
                'match_id': home.id,
                'match_day_id': day.id,
                'match_day_number': day.tag,
                'date': day.datum,
                'opponent_name': _team_display_name(other.mannschaft),
                'progression': progression,
                'outcome': outcome,
            }
            if did_trail:
                trailed[outcome] += 1
                listed.append({**base, 'type': 'deficit'})
            if did_lead:
                led_total += 1
                if outcome != 'W':
                    led_surrendered += 1
                listed.append({**base, 'type': 'lead'})

        trailed_total = sum(trailed.values())
        return {
            'team_id': team.id,
            'deficit': deficit,
            'deficits': {
                'total': trailed_total,
                'turned': trailed['W'],
                'drawn': trailed['D'],
                'lost': trailed['L'],
                'comeback_rate': _rate(trailed['W'], trailed_total),
            },
            'lead_surrendered': {
                'total': led_total,
                'surrendered': led_surrendered,
                'rate': _rate(led_surrendered, led_total),
            },
            'encounters': listed,
        }

    @route.get('/matches/{match_id}/satzchance', response=PublicMatchSatzchanceSchema, auth=None)
    def get_match_satzchance(self, request, match_id: int):
        """Chance for the current (still open) set of a running match (#193): exact convolution of
        the missing arrows' ring distributions, no random numbers."""
        from django.core.cache import caches
        from ninja.errors import HttpError

        cache = caches['public']

        key = f'satzchance:{match_id}'
        cached = cache.get(key)
        if cached is not None:
            return cached

        phases = [Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN]
        first = get_object_or_404(
            Match.objects.select_related('wettkampftag__veranstaltung'),
            id=match_id, wettkampftag__veranstaltung__phase__in=phases,
        )
        second = (
            Match.objects.filter(wettkampftag=first.wettkampftag, nr=first.nr, begegnung=first.begegnung)
            .exclude(id=first.id).first()
        )
        if not second:
            raise HttpError(404, 'Partner match not found')
        home, away = (second, first) if first.scheibennummer % 2 == 0 else (first, second)
        event_id = first.wettkampftag.veranstaltung_id

        passen = list(Passe.objects.filter(match__in=[home, away]).select_related('mannschaftsmitglied'))
        passen_by_match: dict = defaultdict(list)
        for p in passen:
            passen_by_match[p.match_id].append(p)

        # per side and set: member id -> entered arrows; shooters known to the match
        entered: dict = {home.id: defaultdict(lambda: defaultdict(int)),
                         away.id: defaultdict(lambda: defaultdict(int))}
        rings: dict = {home.id: defaultdict(int), away.id: defaultdict(int)}
        known: dict = {home.id: [], away.id: []}
        for p in passen:
            member = p.mannschaftsmitglied.vereinsmitglied_id
            if member not in known[p.match_id]:
                known[p.match_id].append(member)
            for arrow in (p.ringzahl_pfeil1, p.ringzahl_pfeil2):
                if arrow is not None:
                    entered[p.match_id][p.lfd_nr][member] += 1
                    rings[p.match_id][p.lfd_nr] += arrow

        def count(match, satz):
            return sum(entered[match.id][satz].values())

        complete = [count(home, n) >= SATZCHANCE_ARROWS_PER_SIDE and count(away, n) >= SATZCHANCE_ARROWS_PER_SIDE
                    for n in range(1, 6)]
        points = [pt if done else None
                  for pt, done in zip(_satzpunkte_je_satz(home, away, passen_by_match), complete)]
        done_points = [pt for pt in points if pt]
        finished = (
            sum(pt[0] for pt in done_points) >= BEST_MATCH_FINISHED_SET_POINTS
            or sum(pt[1] for pt in done_points) >= BEST_MATCH_FINISHED_SET_POINTS
            or all(complete)
        )
        # Sets are recorded as a whole: the current set is the first one not completely recorded
        # (the next one to be shot, or a partly entered one). Nothing recorded yet → not running.
        any_arrow = any(count(m, n) for m in (home, away) for n in range(1, 6))
        satz = next((n for n in range(1, 6) if not complete[n - 1]), None) if any_arrow else None

        def side(match):
            if satz is None:
                return {'total': 0, 'remaining_arrows': 0}
            penalty = getattr(match, f'strafpunkte_satz{satz}') or 0
            return {
                'total': max(0, rings[match.id][satz] - penalty),
                'remaining_arrows': SATZCHANCE_ARROWS_PER_SIDE - count(match, satz),
            }

        result = {
            'match_id': match_id, 'running': False, 'set_number': None,
            'home': side(home), 'away': side(away), 'chances': None, 'data_basis': 'season',
        }
        if finished or satz is None:
            cache.set(key, result, SATZCHANCE_CACHE_SECONDS)
            return result
        result['running'] = True
        result['set_number'] = satz

        members = set(known[home.id]) | set(known[away.id])
        per_member, pool_loader = _satzchance_distributions(event_id, members)
        pool = None
        pool_loaded = False
        kinds: set[str] = set()
        final: dict = {}
        for match in (home, away):
            arrow_pmfs = []
            missing_known = 0
            for member in known[match.id]:
                missing = 2 - entered[match.id][satz].get(member, 0)
                missing_known += missing
                if not missing:
                    continue
                pmf = per_member[member]
                if pmf is None:
                    if not pool_loaded:
                        pool, pool_loaded = pool_loader(), True
                    pmf = pool
                    kinds.add('season')
                else:
                    kinds.add('shooters')
                arrow_pmfs += [pmf] * missing
            unknown = result['home' if match is home else 'away']['remaining_arrows'] - missing_known
            if unknown > 0:
                if not pool_loaded:
                    pool, pool_loaded = pool_loader(), True
                kinds.add('season')
                arrow_pmfs += [pool] * unknown
            if any(pmf is None for pmf in arrow_pmfs):
                break  # no ring data at all → no estimate possible
            penalty = getattr(match, f'strafpunkte_satz{satz}') or 0
            final[match.id] = _side_final_pmf(rings[match.id][satz], penalty, arrow_pmfs)
        result['data_basis'] = (
            'mixed' if len(kinds) > 1 else 'shooters' if kinds == {'shooters'} else 'season'
        )
        if len(final) == 2:
            ph, pa = final[home.id], final[away.id]
            cum_a = [sum(pa[:x]) for x in range(len(pa) + 1)]  # P(away < x)
            win = sum(ph[x] * cum_a[min(x, len(pa))] for x in range(1, len(ph)))
            loss = sum(pa[x] * sum(ph[:min(x, len(ph))]) for x in range(1, len(pa)))
            home_p, away_p = round(win * 100, 1), round(loss * 100, 1)
            result['chances'] = {
                'home_win': home_p, 'away_win': away_p,
                'draw': max(0.0, round(100 - home_p - away_p, 1)),
            }
        cache.set(key, result, SATZCHANCE_CACHE_SECONDS)
        return result

    @route.get(
        '/veranstaltungen/{veranstaltung_id}/saison-simulation',
        response=PublicSeasonSimulationSchema, auth=None,
    )
    def get_season_simulation(self, request, veranstaltung_id: int):
        """Stored season forecast (#196): reads one row, never calculates (see `wettkampf.tasks`)."""
        v = get_object_or_404(
            Veranstaltung.objects.select_related('liga'), id=veranstaltung_id,
            phase__in=[Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN],
        )
        result = {
            'available': False, 'reason': None, 'calculated_at': None, 'data_day': None,
            'runs': None, 'promotion_places': v.aufstiegsplaetze,
            'relegation_places': v.abstiegsplaetze, 'teams': [],
        }
        if v.liga.modus == Liga.Modus.KOSYSTEM:
            return {**result, 'reason': 'knockout_mode'}
        if v.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            return {**result, 'reason': 'not_running'}
        row = SaisonSimulation.objects.filter(veranstaltung=v).first()
        if row is None:
            return {**result, 'reason': 'not_calculated'}
        result.update(calculated_at=row.berechnet_am, data_day=row.datenstand_tag)
        if row.ergebnis.get('reason'):
            return {**result, 'reason': row.ergebnis['reason']}
        entries = row.ergebnis['teams']
        names = {
            t.id: _team_display_name(t)
            for t in Mannschaft.objects.filter(id__in=[e['team_id'] for e in entries]).select_related('verein')
        }
        teams = sorted(
            ({**e, 'name': names.get(e['team_id'], '')} for e in entries),
            key=lambda e: (e['current_place'] or 999, e['team_id']),
        )
        return {
            **result, 'available': True, 'runs': row.anzahl_laeufe,
            'promotion_places': row.ergebnis.get('promotion_places', v.aufstiegsplaetze),
            'relegation_places': row.ergebnis.get('relegation_places', v.abstiegsplaetze),
            'teams': teams,
        }

    @route.get('/teams/{team_id}/forecast', response=PublicTeamForecastSchema, auth=None)
    def get_team_forecast(self, request, team_id: int, opponent_id: int):
        from django.core.cache import caches
        from django.db.models import Count, Max
        from ninja.errors import HttpError

        cache = caches['public']

        if opponent_id == team_id:
            raise HttpError(400, 'A team cannot be compared with itself.')
        phases = [Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN]
        team = get_object_or_404(
            Mannschaft.objects.select_related('veranstaltung__liga'),
            id=team_id, veranstaltung__phase__in=phases,
        )
        opponent = get_object_or_404(
            Mannschaft, id=opponent_id, veranstaltung_id=team.veranstaltung_id
        )
        knockout = team.veranstaltung.liga.modus == Liga.Modus.KOSYSTEM
        # The result depends on the completed matches only → count + latest id as version marker.
        marker = Match.objects.filter(mannschaft_id__in=[team.id, opponent.id]).aggregate(
            n=Count('id'), last=Max('id')
        )
        key = f"forecast:{team.id}:{opponent.id}:{int(knockout)}:{marker['n']}:{marker['last']}"
        cached = cache.get(key)
        if cached is not None:
            return cached

        sums = _team_set_sums([team.id, opponent.id])
        own, other = sums[team.id], sums[opponent.id]
        result = {
            'team_id': team.id,
            'opponent_id': opponent.id,
            'enough_data': len(own) >= FORECAST_MIN_SETS and len(other) >= FORECAST_MIN_SETS,
            'set_counts': {'team': len(own), 'opponent': len(other)},
            'chances': None,
            'likely_set_points': None,
            'knockout_mode': knockout,
        }
        if result['enough_data']:
            f = _forecast_match(own, other)
            win, loss, draw = f['win'], f['loss'], f['draw']
            if knockout:
                win, loss, draw = win + draw / 2, loss + draw / 2, 0.0
            win_p, loss_p = round(win * 100, 1), round(loss * 100, 1)
            draw_p = 0.0 if knockout else max(0.0, round(100 - win_p - loss_p, 1))
            if knockout:
                loss_p = round(100 - win_p, 1)
            result['chances'] = {'win': win_p, 'draw': draw_p, 'loss': loss_p}
            result['likely_set_points'] = {'team': f['likely'][0], 'opponent': f['likely'][1]}
        cache.set(key, result, FORECAST_CACHE_SECONDS)
        return result
