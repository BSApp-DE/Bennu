import { apiClient } from './client';
import type { TabellenEintrag } from './wettkampf';
import type { CaptchaChallenge, RegisterCaptcha } from './auth';

export type { TabellenEintrag };

export interface PublicLiga {
	id: number;
	name: string;
	discipline_name: string;
	region_name: string;
	parent_league_id: number | null;
	logo_url: string | null;
}

export interface PublicWettkampftagDetail {
	id: number;
	day_number: number;
	date: string;
	location_name: string;
	street: string;
	postal_code: string;
	location_info: string;
	start_time: string;
	host_name: string | null;
}

export interface PublicVeranstaltungDetail {
	id: number;
	sport_year: number;
	phase: number;
	match_days: PublicWettkampftagDetail[];
}

export interface PublicLigaDatei {
	id: number;
	name: string;
	is_pdf: boolean;
}

export interface PublicLigaDetail {
	id: number;
	name: string;
	description: string;
	discipline_name: string;
	region_name: string;
	parent_league_id: number | null;
	parent_league_name: string | null;
	logo_url: string | null;
	files: PublicLigaDatei[];
	current_event: PublicVeranstaltungDetail | null;
	mode: number;
}

export interface BracketTeam {
	team_id: number | null;
	team_name: string | null;
	placeholder: string | null;
	set_points: number | null;
	match_points: number | null;
	is_winner: boolean;
}

export interface BracketMatch {
	match_id: number;
	round: number;
	pairing: number;
	home: BracketTeam;
	away: BracketTeam;
	shoot_off_pending: boolean;
	bracket_parent_home_id: number | null;
	bracket_parent_away_id: number | null;
}

export interface BracketRund {
	number: number;
	label: string;
	is_third_place_round: boolean;
	matches: BracketMatch[];
}

export interface PublicBracket {
	league_id: number;
	event_id: number;
	size: number;
	rounds: BracketRund[];
}

export interface PublicVeranstaltung {
	id: number;
	sport_year: number;
	phase: number;
}

export interface PublicWettkampftag {
	id: number;
	day_number: number;
	date: string;
}

export interface PublicMannschaft {
	id: number;
	name: string;
}

export interface SchuetzeSchnitt {
	member_id: number;
	name: string;
	back_number: number | null;
	day_averages: (number | null)[];
	season_average: number | null;
}

export interface SchuetzeSchnittAlle {
	member_id: number;
	name: string;
	club_name: string;
	day_averages: (number | null)[];
	season_average: number | null;
}

export interface PfeilwertSatz {
	arrow1: number | null;
	arrow2: number | null;
}

export interface SchuetzePfeilwerteMatch {
	member_id: number;
	name: string;
	back_number: number | null;
	match_number: number;
	sets: PfeilwertSatz[];
	average: number | null;
}

export interface BegegnungErgebnis {
	match_id: number;
	round: number;
	pairing: number;
	team_id: number | null;
	team_name: string | null;
	set1: number | null;
	set2: number | null;
	set3: number | null;
	set4: number | null;
	set5: number | null;
	opponent_id: number | null;
	opponent_name: string | null;
	opponent_set1: number | null;
	opponent_set2: number | null;
	opponent_set3: number | null;
	opponent_set4: number | null;
	opponent_set5: number | null;
	set_points_home: number | null;
	set_points_away: number | null;
	match_points_home: number | null;
	match_points_away: number | null;
}

// ── Match-Detail-Types ────────────────────────────────────────────────────────

export interface MatchSchuetze {
	member_id: number;
	name: string;
	back_number: number | null;
	volleys: PfeilwertSatz[];
	average: number | null;
}

export interface MatchTeam {
	team_id: number | null;
	team_name: string | null;
	target_number: number;
	set_points: number | null;
	match_points: number | null;
	sets: (number | null)[];
	penalty_points: number[];
	shooters: MatchSchuetze[];
}

export interface PublicMatchDetail {
	match_id: number;
	round: number;
	pairing: number;
	match_day_id: number;
	match_day_number: number;
	date: string;
	league_id: number;
	league_name: string;
	/** Nachbar-Begegnungen desselben Wettkampftags (Heim-Match-IDs), null an Anfang/Ende. */
	previous_match_id?: number | null;
	next_match_id?: number | null;
	home: MatchTeam;
	away: MatchTeam;
}

// ── Verein-Statistik-Types ────────────────────────────────────────────────────

export interface PublicRegion {
	id: number;
	name: string;
	abbreviation: string;
	parent_id: number | null;
	logo_url: string | null;
	/** Voller hierarchischer Kürzel-Präfix (z. B. für die Identifier-Vorschau bei der Registrierung). */
	full_abbreviation: string;
}

export interface PublicVereinMannschaftVa {
	id: number;
	league_name: string;
	season: string;
}

export interface PublicVereinMannschaft {
	id: number;
	number: number;
	event: PublicVereinMannschaftVa;
}

export interface PublicVerein {
	id: number;
	name: string;
	region: string;
	region_id: number;
	logo_url: string | null;
	website: string;
	description: string;
	email: string;
	founded: number | null;
	teams: PublicVereinMannschaft[];
}

export interface PublicMannschaftMitglied {
	id: number; // Vereinsmitglied.id
	first_name: string;
	last_name: string;
	back_number: number | null;
}

export interface PublicMannschaftVerein {
	id: number;
	name: string;
}

export interface PublicMannschaftVeranstaltung {
	id: number;
	league_id: number;
	league_name: string;
	season: string;
}

export interface PublicTeamRecord {
	team_id: number;
	encounters: number; // decided encounters = wins + draws + losses
	wins: number;
	draws: number;
	losses: number;
	sets_won: number;
	sets_drawn: number;
	sets_lost: number;
	set_win_share: number | null; // percent 0-100, 1 decimal
	set_points_for: number;
	set_points_against: number;
	set_point_quota: number | null; // percent, 1 decimal
}

export interface TeamComparisonTeam {
	id: number;
	name: string;
}

export interface TeamComparisonEncounter {
	match_id: number; // home match id, as used by /ligen/[league_id]/match/[match_id]
	match_day_id: number;
	match_day_number: number;
	date: string | null; // ISO date
	set_points_for: number | null; // null = not played / no result yet
	set_points_against: number | null;
	match_points_for: number | null; // null = not played or shoot-off still open
	match_points_against: number | null;
}

export interface PublicTeamComparison {
	team: TeamComparisonTeam;
	opponent: TeamComparisonTeam;
	wins: number; // from the view of `team`
	draws: number;
	losses: number;
	set_points_for: number;
	set_points_against: number;
	encounters: TeamComparisonEncounter[]; // ascending by match day
}

export interface PublicTeamForecast {
	team_id: number;
	opponent_id: number;
	enough_data: boolean; // both teams have >= 10 completed sets
	set_counts: { team: number; opponent: number };
	chances: { win: number; draw: number; loss: number } | null; // percent, 1 decimal, sum = 100
	likely_set_points: { team: number; opponent: number } | null; // most probable final result (integers)
	knockout_mode: boolean; // true: draws are split 50/50 (shoot-off)
}

export interface PublicMatchSatzchance {
	match_id: number;
	running: boolean; // false: encounter finished or no arrow entered in the current set
	set_number: number | null;
	home: { total: number; remaining_arrows: number };
	away: { total: number; remaining_arrows: number };
	chances: { home_win: number; draw: number; away_win: number } | null; // percent, 1 decimal, sum = 100
	data_basis: 'shooters' | 'season' | 'mixed';
}

export interface SeasonSimulationTeam {
	team_id: number;
	name: string;
	current_place: number | null;
	place_probabilities: number[]; // percent, 1 decimal, index 0 = place 1
	champion: number; // = place_probabilities[0]
	expected_place: number; // 1 decimal
	promotion_probability: number; // percent, chance to finish within the promotion places
	relegation_probability: number; // percent, chance to finish within the relegation places
}

export interface PublicSeasonSimulation {
	available: boolean;
	reason: 'not_enough_data' | 'not_running' | 'knockout_mode' | 'not_calculated' | null;
	calculated_at: string | null; // ISO datetime
	data_day: number | null; // last match day with scored matches
	runs: number | null;
	promotion_places: number; // set per event by the league manager (0 = none)
	relegation_places: number;
	teams: SeasonSimulationTeam[];
}

export type TeamProfileRating = 'very_consistent' | 'consistent' | 'fluctuating';

export interface TeamProfileSetResult {
	rings: number; // team sum of one set (0-60) after penalty points
	set_number: number; // 1-5
	match_day_id: number;
	match_day_number: number;
	date: string | null; // ISO date
	opponent_name: string | null;
	match_id: number; // home match id, as used by /ligen/[league_id]/match/[match_id]
}

export interface PublicTeamResultProfile {
	team_id: number;
	set_count: number;
	enough_data: boolean; // set_count >= 10
	average: number | null;
	std_dev: number | null;
	variation_coefficient: number | null; // percent, 1 decimal
	rating: TeamProfileRating | null;
	best: TeamProfileSetResult | null;
	worst: TeamProfileSetResult | null;
}

export interface StandingsEncounter {
	round: number; // round number within the match day
	opponent_name: string | null;
	match_id: number; // home match id, as used by /ligen/[league_id]/match/[match_id]
	set_points_for: number | null;
	set_points_against: number | null;
	match_points_for: number | null;
	match_points_against: number | null;
	outcome: 'W' | 'D' | 'L' | null; // win / draw / loss
}

export interface StandingsDay {
	match_day_id: number;
	day_number: number;
	date: string | null; // ISO date
	rank: number; // standing AFTER this day
	match_points: number; // cumulative
	set_points_net: number; // cumulative
	has_advantage: boolean;
	day_match_points: number; // match points earned on this day
	day_set_points_for: number;
	day_set_points_against: number;
	day_wins: number;
	day_draws: number;
	day_losses: number;
	encounters: StandingsEncounter[]; // all scored encounters of the team on this day, by round
}

export interface PublicTeamStandingsHistory {
	team_id: number;
	season: string; // "2026/2027"
	team_count: number;
	days: StandingsDay[]; // one entry per scored match day, ascending
}

export interface CloseResultsCount {
	total: number;
	won: number;
	drawn: number;
	lost: number;
	win_rate: number | null; // percent, 1 decimal; null when total is 0
}

export interface PublicTeamCloseResults {
	team_id: number;
	set_rings: number; // threshold used (ring difference of a close set)
	match_set_points: number; // threshold used (set point gap of a close match)
	sets: CloseResultsCount;
	matches: CloseResultsCount;
}

export interface ComebackDeficits {
	total: number;
	turned: number;
	drawn: number;
	lost: number;
	comeback_rate: number | null; // percent, 1 decimal
}

export interface ComebackLead {
	total: number;
	surrendered: number;
	rate: number | null; // percent, 1 decimal
}

export interface ComebackEncounter {
	match_id: number; // home match id, as used by /ligen/[league_id]/match/[match_id]
	match_day_id: number;
	match_day_number: number;
	date: string | null; // ISO date
	opponent_name: string | null;
	type: 'deficit' | 'lead';
	progression: [number, number][]; // running set points (team, opponent) after each completed set
	outcome: 'W' | 'D' | 'L';
}

export interface PublicTeamComeback {
	team_id: number;
	deficit: number; // threshold used
	deficits: ComebackDeficits;
	lead_surrendered: ComebackLead;
	encounters: ComebackEncounter[];
}

export interface PublicMannschaftDetail {
	id: number;
	name: string;
	number: number;
	description: string;
	photo_url: string | null;
	club: PublicMannschaftVerein;
	event: PublicMannschaftVeranstaltung | null;
	members: PublicMannschaftMitglied[];
}

export interface PublicSchuetzeVerein {
	id: number;
	name: string;
}

export interface PublicSchuetzeStatistik {
	event_id: number;
	league_name: string;
	season: string;
	average: number | null;
}

export interface PublicSchuetzeDetail {
	id: number;
	first_name: string;
	last_name: string;
	bio: string;
	photo_url: string | null;
	club: PublicSchuetzeVerein;
	statistics: PublicSchuetzeStatistik[];
}

export interface HitDistributionBucket {
	ring: number;
	count: number;
	share: number; // percent 0-100, 1 decimal
}

export interface PublicShooterHitDistribution {
	event_id: number | null; // null = all seasons
	arrow_count: number;
	distribution: HitDistributionBucket[]; // always 11 entries, ring 0..10
}

export interface ConsistencyStats {
	average: number;
	std_dev: number;
	min?: number | null;
	max?: number | null;
	median?: number | null;
}

export type ConsistencyRating = 'very_consistent' | 'consistent' | 'fluctuating';

export interface PublicShooterConsistency {
	event_id: number | null; // null = all seasons
	pass_count: number;
	enough_data: boolean; // pass_count >= 10
	set: ConsistencyStats | null; // per-set sums 0-20
	arrow: ConsistencyStats | null; // single arrows 0-10 (average + std_dev)
	variation_coefficient: number | null; // percent, 1 decimal
	rating: ConsistencyRating | null;
}

export interface FormCurveDay {
	match_day_id: number;
	day_number: number;
	date: string | null; // ISO date
	pass_count: number;
	average: number; // per arrow, 2 decimals
	moving_average: number; // last <= 3 played days incl. current, weighted by pass count
}

export interface PublicShooterFormCurve {
	event_id: number;
	season: string; // "2026/2027"
	season_average: number | null;
	days: FormCurveDay[];
}

export interface PersonalBestContext {
	league_id: number;
	match_day_id: number;
	match_day_number: number;
	date: string | null; // ISO date
	season: string; // "2025/2026"
	opponent_name: string | null;
	match_id: number; // home match id, as used by /ligen/[league_id]/match/[match_id]
}

export interface PersonalBestSet extends PersonalBestContext {
	rings: number; // 0-20
	set_number: number; // 1-5
}

export interface PersonalBestMatch extends PersonalBestContext {
	average: number; // per arrow, 2 decimals
	rings: number;
	arrow_count: number;
	pass_count: number;
}

export interface PublicShooterPersonalBests {
	event_id: number | null; // null = all seasons
	best_set: PersonalBestSet | null;
	best_match: PersonalBestMatch | null;
}

export interface SetProgressionEntry {
	set_number: number; // 1-5
	pass_count: number;
	average: number | null; // per arrow, 2 decimals; null without passes
}

export interface PublicShooterSetProgression {
	event_id: number | null; // null = all seasons
	overall_average: number | null; // per arrow, 2 decimals
	sets: SetProgressionEntry[]; // always 5 entries
}

export interface VereinSchuetzeSchnitt {
	member_id: number;
	name: string;
	discipline_name: string;
	averages: Record<string, number>; // keys: sportjahr as string, e.g. "2025"
}

export interface VereinSchuetzenSchnittResponse {
	sport_years: number[];
	shooters: VereinSchuetzeSchnitt[];
}

export interface VereinTabellenverlaufPunkt {
	day_number: number;
	rank: number;
}

export interface VereinTabellenverlaufSerie {
	sport_year: number;
	label: string;
	points: VereinTabellenverlaufPunkt[];
}

export interface VereinTabellenverlaufLiga {
	league_id: number;
	league_name: string;
	series: VereinTabellenverlaufSerie[];
}

export interface PublicVersion {
	version: string;
	build_date: string | null;
}

// Issue #95/#96 — öffentliche Zugangsanfrage für Ligaleiter (spiegelt ZugangAnfrageSchema)
export interface ZugangAnfragePayload {
	name: string;
	email: string;
	phone?: string | null;
	region: string;
	parent_league_id?: number | null;
	/** HTML aus dem RichTextEditor (serverseitig bereinigt) */
	message: string;
	captcha: RegisterCaptcha | null;
	/** Honeypot — muss leer bleiben */
	website: string;
}

// Issue #220/#221 — About-Zeitstrahl (spiegelt AboutEntrySchema)
export interface PublicAboutEntry {
	id: number;
	date: string; // ISO-Datum
	title: string;
	/** HTML aus dem Editor (serverseitig bereinigt) */
	text: string;
	/** Anzeige-Granularität, vom Backend berechnet */
	display: 'year' | 'month' | 'day';
}

export const publicApi = {
	getAbout: () => apiClient.get<PublicAboutEntry[]>('/homepage/about'),

	// Kein `/public`-Prefix — liegt unter `/api/version` (Issue #53), gleicher
	// Trust-Level wie `/api/config`, daher hier bei den anderen No-Auth-Wrappern.
	getVersion: () => apiClient.get<PublicVersion>('/version'),

	listLigen: () => apiClient.get<PublicLiga[]>('/public/ligen'),

	getZugangCaptcha: () => apiClient.get<CaptchaChallenge>('/public/zugang-anfragen/captcha'),

	sendeZugangAnfrage: (payload: ZugangAnfragePayload) =>
		apiClient.post<void>('/public/zugang-anfragen', payload),

	getLiga: (ligaId: number) => apiClient.get<PublicLigaDetail>(`/public/ligen/${ligaId}`),

	getBracket: (ligaId: number, veranstaltungId?: number) =>
		apiClient.get<PublicBracket>(
			`/public/ligen/${ligaId}/bracket${veranstaltungId !== undefined ? `?event_id=${veranstaltungId}` : ''}`
		),

	listVeranstaltungen: (ligaId: number) =>
		apiClient.get<PublicVeranstaltung[]>(`/public/veranstaltungen?league_id=${ligaId}`),

	listWettkampftage: (veranstaltungId: number) =>
		apiClient.get<PublicWettkampftag[]>(`/public/wettkampftage?event_id=${veranstaltungId}`),

	getTabelle: (veranstaltungId: number, beforeTag?: number) =>
		apiClient.get<TabellenEintrag[]>(
			`/public/tabelle/${veranstaltungId}${beforeTag !== undefined ? `?before_tag=${beforeTag}` : ''}`
		),

	getErgebnisse: (wettkampftagId: number) =>
		apiClient.get<BegegnungErgebnis[]>(`/public/ergebnisse/${wettkampftagId}`),

	listMannschaften: (veranstaltungId: number) =>
		apiClient.get<PublicMannschaft[]>(`/public/mannschaften?event_id=${veranstaltungId}`),

	getMannschaftDetail: (mannschaftId: number) =>
		apiClient.get<PublicMannschaftDetail>(`/public/mannschaften/${mannschaftId}`),

	getTeamCloseResults: (teamId: number, setRings: number, matchSetPoints: number) =>
		apiClient.get<PublicTeamCloseResults>(
			`/public/teams/${teamId}/close-results?set_rings=${setRings}&match_set_points=${matchSetPoints}`
		),

	getTeamComeback: (teamId: number, deficit: number) =>
		apiClient.get<PublicTeamComeback>(`/public/teams/${teamId}/comeback?deficit=${deficit}`),

	getTeamStandingsHistory: (teamId: number) =>
		apiClient.get<PublicTeamStandingsHistory>(`/public/teams/${teamId}/standings-history`),

	getTeamResultProfile: (teamId: number) =>
		apiClient.get<PublicTeamResultProfile>(`/public/teams/${teamId}/result-profile`),

	getTeamComparison: (teamId: number, opponentId: number) =>
		apiClient.get<PublicTeamComparison>(
			`/public/teams/${teamId}/comparison?opponent_id=${opponentId}`
		),

	getTeamForecast: (teamId: number, opponentId: number) =>
		apiClient.get<PublicTeamForecast>(`/public/teams/${teamId}/forecast?opponent_id=${opponentId}`),

	getTeamRecord: (teamId: number) =>
		apiClient.get<PublicTeamRecord>(`/public/teams/${teamId}/record`),

	getStatistikSchnitte: (veranstaltungId: number, mannschaftId: number) =>
		apiClient.get<SchuetzeSchnitt[]>(
			`/public/statistik/schnitte?event_id=${veranstaltungId}&team_id=${mannschaftId}`
		),

	getStatistikSchnitteAlle: (veranstaltungId: number) =>
		apiClient.get<SchuetzeSchnittAlle[]>(
			`/public/statistik/schnitte/alle?event_id=${veranstaltungId}`
		),

	getStatistikPfeilwerte: (veranstaltungId: number, mannschaftId: number, wettkampftagId: number) =>
		apiClient.get<SchuetzePfeilwerteMatch[]>(
			`/public/statistik/pfeilwerte?event_id=${veranstaltungId}&team_id=${mannschaftId}&match_day_id=${wettkampftagId}`
		),

	// Ergebnisliste läuft über die neue PDFme-Engine (Issue #80, WP7) — kein Auth-Token nötig,
	// da öffentlich zugänglich. Siehe $lib/pdf/publicPrint.ts für die eigentliche Generierung.
	getErgebnislisteVorlage: () =>
		apiClient.get<Record<string, unknown>>('/public/druckvorlagen/ergebnisliste/standard'),

	getErgebnislisteDruckdaten: (wettkampftagId: number) =>
		apiClient.get<Record<string, unknown>[]>(
			`/public/wettkampftage/${wettkampftagId}/druckdaten/ergebnisliste`
		),

	listRegionen: () => apiClient.get<PublicRegion[]>('/public/regionen'),

	/** Nur Regionen ohne Unterregionen — Vereine hängen immer an der untersten Region. */
	getUntersteRegionen: () => apiClient.get<PublicRegion[]>('/public/regionen?leaf_only=true'),

	listVereine: () => apiClient.get<PublicVerein[]>('/public/vereine'),

	getVerein: (vereinId: number) => apiClient.get<PublicVerein>(`/public/vereine/${vereinId}`),

	getVereinSchuetzenSchnitt: (vereinId: number) =>
		apiClient.get<VereinSchuetzenSchnittResponse>(`/public/vereine/${vereinId}/schuetzen-schnitt`),

	getVereinTabellenverlauf: (vereinId: number) =>
		apiClient.get<VereinTabellenverlaufLiga[]>(`/public/vereine/${vereinId}/tabellenverlauf`),

	getMatchDetail: (matchId: number) =>
		apiClient.get<PublicMatchDetail>(`/public/matches/${matchId}`),

	getMatchSatzchance: (matchId: number) =>
		apiClient.get<PublicMatchSatzchance>(`/public/matches/${matchId}/satzchance`),

	getSaisonSimulation: (eventId: number) =>
		apiClient.get<PublicSeasonSimulation>(`/public/veranstaltungen/${eventId}/saison-simulation`),

	getSchuetze: (mitgliedId: number) =>
		apiClient.get<PublicSchuetzeDetail>(`/public/schuetzen/${mitgliedId}`),

	getShooterHitDistribution: (memberId: number, eventId?: number | null) =>
		apiClient.get<PublicShooterHitDistribution>(
			`/public/shooters/${memberId}/hit-distribution${eventId != null ? `?event_id=${eventId}` : ''}`
		),

	getShooterFormCurve: (memberId: number, eventId: number) =>
		apiClient.get<PublicShooterFormCurve>(
			`/public/shooters/${memberId}/form-curve?event_id=${eventId}`
		),

	getShooterSetProgression: (memberId: number, eventId?: number | null) =>
		apiClient.get<PublicShooterSetProgression>(
			`/public/shooters/${memberId}/set-progression${eventId != null ? `?event_id=${eventId}` : ''}`
		),

	getShooterPersonalBests: (memberId: number, eventId?: number | null) =>
		apiClient.get<PublicShooterPersonalBests>(
			`/public/shooters/${memberId}/personal-bests${eventId != null ? `?event_id=${eventId}` : ''}`
		),

	getShooterConsistency: (memberId: number, eventId?: number | null) =>
		apiClient.get<PublicShooterConsistency>(
			`/public/shooters/${memberId}/consistency${eventId != null ? `?event_id=${eventId}` : ''}`
		)
};
