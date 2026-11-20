import { apiClient as client } from './client';

export interface Disziplin {
	id: number;
	name: string;
}

export interface LigaDatei {
	id: number;
	name: string;
	is_pdf: boolean;
	uploaded_at: string;
}

export interface UserMini {
	id: number;
	email: string;
}

export interface Liga {
	id: number;
	name: string;
	region_id: number;
	region_name: string;
	discipline_id: number;
	discipline_name: string;
	parent_league_id: number | null;
	parent_league_name: string | null;
	manager_id: number | null;
	manager_email: string | null;
	co_managers: UserMini[];
	description: string;
	logo_url: string | null;
	files: LigaDatei[];
	total_matches: number;
	scored_matches: number;
	mode: number;
	has_events: boolean;
}

export interface CreateLigaData {
	name: string;
	region_id: number;
	discipline_id: number;
	parent_league_id?: number | null;
	manager_id?: number | null;
	description?: string;
	mode?: number;
}

export interface UpdateLigaData {
	name?: string;
	region_id?: number;
	discipline_id?: number;
	parent_league_id?: number | null;
	manager_id?: number | null;
	co_manager_ids?: number[];
	description?: string;
	mode?: number;
}

export interface StandardVorlage {
	document_type: string;
	template_id: number;
	template_name: string;
}

export interface Veranstaltung {
	id: number;
	name: string;
	sport_year: number;
	league_id: number;
	league_name: string;
	// Liga.Modus (1 = Satzsystem, 2 = KO-System) — bestimmt, welche Spielplan-Template-Editor-
	// Ansicht auf der Veranstaltungs-Detailseite angezeigt wird (Issue #67).
	// Optional, da bestehende Test-Fixtures (schreibgeschützt) dieses Feld nicht kennen —
	// Backend liefert es real immer.
	league_mode?: number;
	// Abgeleitet aus Liga.verantwortlicher + Liga.co_verantwortliche (Issue #7/#8) —
	// kein eigenes Veranstaltungsfeld mehr, kann mehrere Personen enthalten.
	league_managers: UserMini[];
	registration_deadline: string;
	size: number;
	phase: 1 | 2 | 3;
	has_custom_schedule: boolean;
	// Optional, da bestehende Test-Fixtures (schreibgeschützt) dieses Feld nicht kennen —
	// Backend liefert es real immer (Default 0.00). Als JSON-String (Pydantic-Default-
	// Serialisierung für Decimal-Felder), siehe Issue #14.
	entry_fee?: string;
	// Optional aus demselben Grund wie entry_fee (schreibgeschützte Fixtures); Backend liefert
	// sie real immer (Default 0). Auf-/Abstiegsplätze je Veranstaltung (Issue #195).
	promotion_places?: number;
	relegation_places?: number;
	// Optional, da bestehende Test-Fixtures (schreibgeschützt) dieses Feld nicht kennen —
	// Backend liefert es real immer (Default []).
	default_templates?: StandardVorlage[];
}

export interface SpielplanTemplateRow {
	number: number;
	pair: number;
	home: number;
	away: number;
	// Nur für KO-Ligen (Issue #66/#67) — bei Satzsystem-Ligen unbenutzt.
	target_home?: number;
	target_away?: number;
	parent_number?: number;
	parent_home?: number;
	parent_away?: number;
}

export interface SpielplanTemplate {
	rows: SpielplanTemplateRow[];
	is_custom: boolean;
}

export interface CreateVeranstaltungData {
	name: string;
	sport_year: number;
	league_id: number;
	registration_deadline: string;
	size: 4 | 6 | 8;
	entry_fee?: number;
	promotion_places?: number;
	relegation_places?: number;
}

export interface UpdateVeranstaltungData {
	name?: string;
	sport_year?: number;
	league_id?: number;
	registration_deadline?: string;
	size?: 4 | 6 | 8;
	phase?: 1 | 2 | 3;
	entry_fee?: number;
	// dokument_typ -> vorlage_id (null entfernt einen bestehenden Override wieder)
	default_templates?: Record<string, number | null>;
}

export interface Wettkampftag {
	id: number;
	event_id: number;
	event_name: string;
	event_phase: number;
	day_number: number;
	date: string;
	street: string;
	postal_code: string;
	location_name: string;
	location_info: string;
	start_time: string;
	host_id: number | null;
	host_name: string | null;
	/** `undefined` (ältere Antworten/Fixtures) gilt als `true` = berechtigt. */
	host_authorized?: boolean;
	total_matches: number;
	scored_matches: number;
	league_mode: number;
}

export interface WettkampftagPin {
	code: string;
	valid_until: string;
	is_valid: boolean;
}

export interface WettkampftagVerbindung {
	id: number;
	device_name: string;
	fingerprint: string;
	connected_since: string;
	last_active: string | null;
	expires_at: string;
	is_valid: boolean;
}

export interface WettkampftagVerbindungen {
	pin: WettkampftagPin | null;
	connections: WettkampftagVerbindung[];
	app_link: string | null;
}

export interface CreateWettkampftagData {
	event_id: number;
	day_number: number;
	date: string;
	street?: string;
	postal_code?: string;
	location_name?: string;
	location_info?: string;
	start_time?: string;
	host_id?: number | null;
	host_authorized?: boolean;
}

export interface UpdateWettkampftagData {
	day_number?: number;
	date?: string;
	street?: string;
	postal_code?: string;
	location_name?: string;
	location_info?: string;
	start_time?: string;
	host_id?: number | null;
	host_authorized?: boolean;
}

export interface Mannschaft {
	id: number;
	club_id: number;
	club_name: string;
	sport_year: number;
	/** Automatisch aus Liga-Hierarchie berechnet: höchste Liga = 1 */
	number: number;
	event_id: number | null;
	event_name: string | null;
	/** 1=Geplant, 2=Laufend, 3=Abgeschlossen — null wenn noch im Pool */
	event_phase: number | null;
	league_id: number | null;
	league_name: string | null;
	discipline_id: number | null;
	discipline_name: string | null;
	members_count: number;
	/** Wurde die Nummer manuell festgelegt (überschreibt automatische Liga-Hierarchie-Vergabe)? */
	number_pinned: boolean;
	/** True, wenn eine andere Mannschaft desselben Vereins/Sportjahres/Disziplin dieselbe Nummer trägt */
	number_duplicate: boolean;
	start_position: number | null;
	description: string;
	photo_url: string | null;
}

export interface CreateMannschaftData {
	club_id: number;
	sport_year: number;
	discipline_id: number;
}

export interface UpdateMannschaftData {
	number?: number;
	number_pinned?: boolean;
	description?: string;
}

export interface VorjahresMannschaftInfo {
	team_id: number;
	club_id: number;
	club_name: string;
	position: number;
}

export interface VorjahresLigaSection {
	league_id: number | null;
	league_name: string | null;
	event_exists: boolean;
	teams: VorjahresMannschaftInfo[];
}

export interface VorjahresMannschaftenResponse {
	league_above: VorjahresLigaSection;
	own_league: VorjahresLigaSection;
	leagues_below: VorjahresLigaSection[];
}

export interface AssignMannschaftData {
	event_id: number;
}

export interface EinsatzVeranstaltung {
	event_id: number;
	label: string;
	discipline: string;
	same_discipline: boolean;
	team: string;
	appearances: number[];
}

export interface EinsatzMitglied {
	member_id: number;
	first_name: string;
	last_name: string;
	current_teams: string[];
	events: EinsatzVeranstaltung[];
}

export interface Mannschaftsmitglied {
	id: number;
	team_id: number;
	member_id: number;
	member_name: string;
	back_number: number | null;
}

/** Aufstellungsvergleich (#198/#199): 1..3 Varianten à 3 Mannschaftsmitglied-IDs, nur lesend */
export interface LineupCompareIn {
	opponent_id?: number | null;
	variants: number[][];
}

export interface LineupVariantOut {
	member_ids: number[];
	set_average: number;
	set_std_dev: number;
	data_basis: 'shooters' | 'season' | 'mixed';
	chances: { win: number; draw: number; loss: number } | null;
	expected_set_points: { team: number; opponent: number } | null;
}

export interface LineupCompareOut {
	team_id: number;
	opponent_id: number | null;
	variants: LineupVariantOut[];
	best_variant: number | null;
	opponent_enough_data: boolean | null;
}

export interface CreateMannschaftsmitgliedData {
	member_id: number;
	back_number?: number | null;
}

// ── Durchführung ─────────────────────────────────────────────────────────────

export interface Passe {
	id: number;
	match_id: number;
	team_member_id: number;
	member_name: string;
	back_number: number | null;
	sequence_number: number;
	ring_value_arrow1: number | null;
	ring_value_arrow2: number | null;
}

export interface WettkampfMatch {
	id: number;
	match_day_id: number;
	number: number;
	pairing: number;
	team_id: number | null;
	team_name: string | null;
	target_number: number;
	set_points: number | null;
	match_points: number | null;
	penalty_points_set1: number;
	penalty_points_set2: number;
	penalty_points_set3: number;
	penalty_points_set4: number;
	penalty_points_set5: number;
	volleys: Passe[];
	bracket_parent_home_id: number | null;
	bracket_parent_away_id: number | null;
	advantage_home: boolean | null;
	shoot_off_pending: boolean;
}

export interface Begegnung {
	number: number;
	pairing: number;
	match_home: WettkampfMatch;
	match_away: WettkampfMatch;
}

export interface TabellenEintrag {
	position: number;
	team_id: number;
	team_name: string;
	club_id: number;
	club_name: string;
	match_points: number;
	match_points_neg: number;
	set_points_net: number;
	set_points_pos: number;
	set_points_neg: number;
	start_position: number | null;
	avg_set_score: number | null;
	has_advantage: boolean;
}

export interface PasseInput {
	team_member_id: number;
	sequence_number: number;
	ring_value_arrow1: number | null;
	ring_value_arrow2: number | null;
}

export interface MatchInput {
	id: number;
	penalty_points_set1: number;
	penalty_points_set2: number;
	penalty_points_set3: number;
	penalty_points_set4: number;
	penalty_points_set5: number;
	volleys: PasseInput[];
	advantage_home?: boolean | null;
}

export interface SchusszettelSaveData {
	match_home: MatchInput;
	match_away: MatchInput;
}

export interface AdvanceBracketResponse {
	advanced_rounds: number;
	updated_matches: number[];
}

export const wettkampfApi = {
	// Disziplinen
	listDisziplinen: (token: string) => client.get<Disziplin[]>('/disziplinen', token),

	// Ligen
	listLigen: (token: string) => client.get<Liga[]>('/ligen', token),
	getLiga: (token: string, id: number) => client.get<Liga>(`/ligen/${id}`, token),
	createLiga: (token: string, data: CreateLigaData) => client.post<Liga>('/ligen', data, token),
	updateLiga: (token: string, id: number, data: UpdateLigaData) =>
		client.patch<Liga>(`/ligen/${id}`, data, token),
	deleteLiga: (token: string, id: number) => client.delete(`/ligen/${id}`, token),
	uploadLigaLogo: (token: string, ligaId: number, file: File) => {
		const fd = new FormData();
		fd.append('logo', file);
		return client.uploadFile<Liga>(`/ligen/${ligaId}/logo`, fd, token);
	},
	deleteLigaLogo: (token: string, ligaId: number) =>
		client.delete<void>(`/ligen/${ligaId}/logo`, token),
	uploadLigaDatei: (token: string, ligaId: number, name: string, file: File) => {
		const fd = new FormData();
		fd.append('name', name);
		fd.append('datei', file);
		return client.uploadFile<LigaDatei>(`/ligen/${ligaId}/dateien`, fd, token);
	},
	deleteLigaDatei: (token: string, ligaId: number, dateiId: number) =>
		client.delete<void>(`/ligen/${ligaId}/dateien/${dateiId}`, token),

	// Veranstaltungen
	listVeranstaltungen: (token: string, sportjahr?: number, includeAbgeschlossen = false) => {
		const params = new URLSearchParams();
		if (sportjahr) params.set('sport_year', String(sportjahr));
		if (includeAbgeschlossen) params.set('include_completed', 'true');
		const query = params.toString();
		return client.get<Veranstaltung[]>(
			query ? `/veranstaltungen?${query}` : '/veranstaltungen',
			token
		);
	},
	listSportjahre: (token: string, includeAbgeschlossen = false) =>
		client.get<number[]>(
			includeAbgeschlossen
				? '/veranstaltungen/sportjahre?include_completed=true'
				: '/veranstaltungen/sportjahre',
			token
		),
	getVeranstaltung: (token: string, id: number) =>
		client.get<Veranstaltung>(`/veranstaltungen/${id}`, token),
	createVeranstaltung: (token: string, data: CreateVeranstaltungData) =>
		client.post<Veranstaltung>('/veranstaltungen', data, token),
	updateVeranstaltung: (token: string, id: number, data: UpdateVeranstaltungData) =>
		client.patch<Veranstaltung>(`/veranstaltungen/${id}`, data, token),
	deleteVeranstaltung: (token: string, id: number) =>
		client.delete(`/veranstaltungen/${id}`, token),
	getSpielplanTemplate: (token: string, id: number) =>
		client.get<SpielplanTemplate>(`/veranstaltungen/${id}/spielplan-template`, token),
	setSpielplanTemplate: (token: string, id: number, rows: SpielplanTemplateRow[]) =>
		client.patch<SpielplanTemplate>(`/veranstaltungen/${id}/spielplan-template`, { rows }, token),
	resetSpielplanTemplate: (token: string, id: number) =>
		client.delete<void>(`/veranstaltungen/${id}/spielplan-template`, token),

	// Wettkampftage
	listWettkampftage: (token: string, veranstaltungId: number) =>
		client.get<Wettkampftag[]>(`/wettkampftage?event_id=${veranstaltungId}`, token),
	listAlleWettkampftage: (token: string) => client.get<Wettkampftag[]>('/wettkampftage', token),
	getWettkampftag: (token: string, id: number) =>
		client.get<Wettkampftag>(`/wettkampftage/${id}`, token),
	// event_id wird im Body mitgeschickt (nicht in der URL), um den Routing-Konflikt
	// mit PATCH /wettkampftage/{id} zu vermeiden (gleiche URL-Pattern → Django gibt 405)
	createWettkampftag: (token: string, data: CreateWettkampftagData) =>
		client.post<Wettkampftag>('/wettkampftage', data, token),
	updateWettkampftag: (token: string, id: number, data: UpdateWettkampftagData) =>
		client.patch<Wettkampftag>(`/wettkampftage/${id}`, data, token),
	deleteWettkampftag: (token: string, id: number) => client.delete(`/wettkampftage/${id}`, token),
	getWettkampftagVerbindungen: (token: string, id: number) =>
		client.get<WettkampftagVerbindungen>(`/wettkampftage/${id}/token`, token),
	generateWettkampftagPin: (token: string, id: number) =>
		client.post<WettkampftagPin>(`/wettkampftage/${id}/token`, {}, token),
	deleteWettkampftagPin: (token: string, id: number) =>
		client.delete(`/wettkampftage/${id}/token`, token),
	trenneVerbindung: (token: string, id: number, verbindungId: number) =>
		client.delete(`/wettkampftage/${id}/verbindungen/${verbindungId}`, token),
	trenneAlleVerbindungen: (token: string, id: number) =>
		client.delete(`/wettkampftage/${id}/verbindungen`, token),

	// Mannschaften
	listMannschaften: (
		token: string,
		params: {
			club_id?: number;
			sport_year?: number;
			event_id?: number;
			pool?: boolean;
		} = {}
	) => {
		const q = new URLSearchParams();
		if (params.club_id) q.set('club_id', String(params.club_id));
		if (params.sport_year) q.set('sport_year', String(params.sport_year));
		if (params.event_id) q.set('event_id', String(params.event_id));
		if (params.pool) q.set('pool', 'true');
		const qs = q.toString();
		return client.get<Mannschaft[]>(`/mannschaften${qs ? `?${qs}` : ''}`, token);
	},
	getMannschaft: (token: string, id: number) =>
		client.get<Mannschaft>(`/mannschaften/${id}`, token),
	createMannschaft: (token: string, data: CreateMannschaftData) =>
		client.post<Mannschaft>('/mannschaften', data, token),
	deleteMannschaft: (token: string, id: number) => client.delete(`/mannschaften/${id}`, token),
	updateMannschaft: (token: string, id: number, data: UpdateMannschaftData) =>
		client.patch<Mannschaft>(`/mannschaften/${id}`, data, token),
	assignMannschaft: (token: string, id: number, data: AssignMannschaftData) =>
		client.post<Mannschaft>(`/mannschaften/${id}/assign`, data, token),
	uebernehmeSchuetzen: (token: string, zielMannschaftId: number, quelleMannschaftId: number) =>
		client.post<Mannschaft>(
			`/mannschaften/${zielMannschaftId}/uebernehme-schuetzen`,
			{ source_team_id: quelleMannschaftId },
			token
		),
	unassignMannschaft: (token: string, id: number) =>
		client.post<Mannschaft>(`/mannschaften/${id}/unassign`, {}, token),
	uploadFoto: (token: string, mannschaftId: number, file: File) => {
		const fd = new FormData();
		fd.append('foto', file);
		return client.uploadFile<Mannschaft>(`/mannschaften/${mannschaftId}/foto`, fd, token);
	},
	deleteFoto: (token: string, mannschaftId: number) =>
		client.delete<void>(`/mannschaften/${mannschaftId}/foto`, token),
	addPlatzhalter: (token: string, veranstaltungId: number) =>
		client.post<Mannschaft>(`/veranstaltungen/${veranstaltungId}/platzhalter`, {}, token),
	getVorjahresMannschaften: (token: string, veranstaltungId: number, gleichesJahr?: boolean) =>
		client.get<VorjahresMannschaftenResponse>(
			`/veranstaltungen/${veranstaltungId}/vorjahres-mannschaften${gleichesJahr ? '?same_year=true' : ''}`,
			token
		),
	getEinsatzuebersicht: (token: string, veranstaltungId: number) =>
		client.get<EinsatzMitglied[]>(`/veranstaltungen/${veranstaltungId}/einsatzuebersicht`, token),

	// Mannschaftsmitglieder
	listMitglieder: (token: string, mannschaftId: number) =>
		client.get<Mannschaftsmitglied[]>(`/mannschaften/${mannschaftId}/mitglieder`, token),
	compareLineups: (token: string, mannschaftId: number, data: LineupCompareIn) =>
		client.post<LineupCompareOut>(
			`/mannschaften/${mannschaftId}/aufstellungsvergleich`,
			data,
			token
		),
	addMitglied: (token: string, mannschaftId: number, data: CreateMannschaftsmitgliedData) =>
		client.post<Mannschaftsmitglied>(`/mannschaften/${mannschaftId}/mitglieder`, data, token),
	updateMitglied: (token: string, id: number, data: { back_number?: number | null }) =>
		client.patch<Mannschaftsmitglied>(`/mannschaftsmitglieder/${id}`, data, token),
	removeMitglied: (token: string, id: number) =>
		client.delete(`/mannschaftsmitglieder/${id}`, token),

	// Tabelle & Startaufstellung
	getTabelle: (
		token: string,
		veranstaltungId: number,
		beforeTag?: number,
		wettkampftagId?: number
	) => {
		const params = new URLSearchParams();
		if (beforeTag !== undefined) params.set('before_tag', String(beforeTag));
		if (wettkampftagId !== undefined) params.set('match_day_id', String(wettkampftagId));
		const qs = params.toString();
		return client.get<TabellenEintrag[]>(
			`/veranstaltungen/${veranstaltungId}/tabelle${qs ? `?${qs}` : ''}`,
			token
		);
	},
	setStartaufstellung: (token: string, veranstaltungId: number, mannschaftIds: number[]) =>
		client.post<TabellenEintrag[]>(
			`/veranstaltungen/${veranstaltungId}/tabelle/startaufstellung`,
			{ team_ids: mannschaftIds },
			token
		),

	// Manueller Tabellen-Vorteil (Issue #71)
	getVorteile: (token: string, wettkampftagId: number) =>
		client.get<number[]>(`/wettkampftage/${wettkampftagId}/vorteil`, token),
	setVorteil: (token: string, wettkampftagId: number, mannschaftId: number) =>
		client.post<void>(`/wettkampftage/${wettkampftagId}/vorteil`, { team_id: mannschaftId }, token),
	removeVorteil: (token: string, wettkampftagId: number, mannschaftId: number) =>
		client.delete<void>(`/wettkampftage/${wettkampftagId}/vorteil/${mannschaftId}`, token),

	// Spielplan
	getSpielplan: (token: string, wettkampftagId: number) =>
		client.get<Begegnung[]>(`/wettkampftage/${wettkampftagId}/spielplan`, token),
	createSpielplan: (token: string, wettkampftagId: number) =>
		client.post<Begegnung[]>(`/wettkampftage/${wettkampftagId}/spielplan`, {}, token),
	deleteSpielplan: (token: string, wettkampftagId: number) =>
		client.delete(`/wettkampftage/${wettkampftagId}/spielplan`, token),
	advanceBracket: (token: string, wettkampftagId: number, dryRun = false) =>
		client.post<AdvanceBracketResponse>(
			`/wettkampftage/${wettkampftagId}/advance-bracket${dryRun ? '?dry_run=true' : ''}`,
			{},
			token
		),

	// Schusszettel
	getSchusszettel: (token: string, matchId: number) =>
		client.get<Begegnung>(`/schusszettel/${matchId}`, token),
	saveSchusszettel: (token: string, data: SchusszettelSaveData) =>
		client.post<Begegnung>('/schusszettel', data, token)
};
