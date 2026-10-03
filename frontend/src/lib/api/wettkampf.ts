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
	disziplin_id: number;
	disziplin_name: string;
	uebergeordnete_liga_id: number | null;
	uebergeordnete_liga_name: string | null;
	verantwortlicher_id: number | null;
	verantwortlicher_email: string | null;
	co_verantwortliche: UserMini[];
	beschreibung: string;
	logo_url: string | null;
	dateien: LigaDatei[];
	total_matches: number;
	scored_matches: number;
	modus: number;
	hat_veranstaltungen: boolean;
}

export interface CreateLigaData {
	name: string;
	region_id: number;
	disziplin_id: number;
	uebergeordnete_liga_id?: number | null;
	verantwortlicher_id?: number | null;
	beschreibung?: string;
	modus?: number;
}

export interface UpdateLigaData {
	name?: string;
	region_id?: number;
	disziplin_id?: number;
	uebergeordnete_liga_id?: number | null;
	verantwortlicher_id?: number | null;
	co_verantwortliche_ids?: number[];
	beschreibung?: string;
	modus?: number;
}

export interface StandardVorlage {
	dokument_typ: string;
	vorlage_id: number;
	vorlage_name: string;
}

export interface Veranstaltung {
	id: number;
	name: string;
	sportjahr: number;
	liga_id: number;
	liga_name: string;
	// Liga.Modus (1 = Satzsystem, 2 = KO-System) — bestimmt, welche Spielplan-Template-Editor-
	// Ansicht auf der Veranstaltungs-Detailseite angezeigt wird (Issue #67).
	// Optional, da bestehende Test-Fixtures (schreibgeschützt) dieses Feld nicht kennen —
	// Backend liefert es real immer.
	liga_modus?: number;
	// Abgeleitet aus Liga.verantwortlicher + Liga.co_verantwortliche (Issue #7/#8) —
	// kein eigenes Veranstaltungsfeld mehr, kann mehrere Personen enthalten.
	ligaleiter: UserMini[];
	meldedeadline: string;
	groesse: number;
	phase: 1 | 2 | 3;
	has_custom_spielplan: boolean;
	// Optional, da bestehende Test-Fixtures (schreibgeschützt) dieses Feld nicht kennen —
	// Backend liefert es real immer (Default 0.00). Als JSON-String (Pydantic-Default-
	// Serialisierung für Decimal-Felder), siehe Issue #14.
	startgeld?: string;
	// Optional, da bestehende Test-Fixtures (schreibgeschützt) dieses Feld nicht kennen —
	// Backend liefert es real immer (Default []).
	standard_vorlagen?: StandardVorlage[];
}

export interface SpielplanTemplateRow {
	nr: number;
	beg: number;
	home: number;
	away: number;
	// Nur für KO-Ligen (Issue #66/#67) — bei Satzsystem-Ligen unbenutzt.
	scheibe_home?: number;
	scheibe_away?: number;
	parent_nr?: number;
	parent_home?: number;
	parent_away?: number;
}

export interface SpielplanTemplate {
	rows: SpielplanTemplateRow[];
	is_custom: boolean;
}

export interface CreateVeranstaltungData {
	name: string;
	sportjahr: number;
	liga_id: number;
	meldedeadline: string;
	groesse: 4 | 6 | 8;
	startgeld?: number;
}

export interface UpdateVeranstaltungData {
	name?: string;
	sportjahr?: number;
	liga_id?: number;
	meldedeadline?: string;
	groesse?: 4 | 6 | 8;
	phase?: 1 | 2 | 3;
	startgeld?: number;
	// dokument_typ -> vorlage_id (null entfernt einen bestehenden Override wieder)
	standard_vorlagen?: Record<string, number | null>;
}

export interface Wettkampftag {
	id: number;
	veranstaltung_id: number;
	veranstaltung_name: string;
	veranstaltung_phase: number;
	tag: number;
	datum: string;
	strasse: string;
	plz: string;
	ortsname: string;
	ortsinfo: string;
	beginn: string;
	ausrichter_id: number | null;
	ausrichter_name: string | null;
	/** `undefined` (ältere Antworten/Fixtures) gilt als `true` = berechtigt. */
	ausrichter_berechtigt?: boolean;
	total_matches: number;
	scored_matches: number;
	liga_modus: number;
}

export interface WettkampftagToken {
	code: string;
	expires_at: string;
	is_valid: boolean;
	app_link: string | null;
}

export interface CreateWettkampftagData {
	veranstaltung_id: number;
	tag: number;
	datum: string;
	strasse?: string;
	plz?: string;
	ortsname?: string;
	ortsinfo?: string;
	beginn?: string;
	ausrichter_id?: number | null;
	ausrichter_berechtigt?: boolean;
}

export interface UpdateWettkampftagData {
	tag?: number;
	datum?: string;
	strasse?: string;
	plz?: string;
	ortsname?: string;
	ortsinfo?: string;
	beginn?: string;
	ausrichter_id?: number | null;
	ausrichter_berechtigt?: boolean;
}

export interface Mannschaft {
	id: number;
	verein_id: number;
	verein_name: string;
	sportjahr: number;
	/** Automatisch aus Liga-Hierarchie berechnet: höchste Liga = 1 */
	nummer: number;
	veranstaltung_id: number | null;
	veranstaltung_name: string | null;
	/** 1=Geplant, 2=Laufend, 3=Abgeschlossen — null wenn noch im Pool */
	veranstaltung_phase: number | null;
	liga_id: number | null;
	liga_name: string | null;
	disziplin_id: number | null;
	disziplin_name: string | null;
	mitglieder_count: number;
	/** Wurde die Nummer manuell festgelegt (überschreibt automatische Liga-Hierarchie-Vergabe)? */
	nummer_fixiert: boolean;
	/** True, wenn eine andere Mannschaft desselben Vereins/Sportjahres/Disziplin dieselbe Nummer trägt */
	nummer_doppelt: boolean;
	startposition: number | null;
	beschreibung: string;
	foto_url: string | null;
}

export interface CreateMannschaftData {
	verein_id: number;
	sportjahr: number;
	disziplin_id: number;
}

export interface UpdateMannschaftData {
	nummer?: number;
	nummer_fixiert?: boolean;
	beschreibung?: string;
}

export interface VorjahresMannschaftInfo {
	mannschaft_id: number;
	verein_id: number;
	verein_name: string;
	position: number;
}

export interface VorjahresLigaSection {
	liga_id: number | null;
	liga_name: string | null;
	veranstaltung_exists: boolean;
	mannschaften: VorjahresMannschaftInfo[];
}

export interface VorjahresMannschaftenResponse {
	liga_darueber: VorjahresLigaSection;
	eigene_liga: VorjahresLigaSection;
	ligen_darunter: VorjahresLigaSection[];
}

export interface AssignMannschaftData {
	veranstaltung_id: number;
}

export interface EinsatzVeranstaltung {
	veranstaltung_id: number;
	bezeichnung: string;
	disziplin: string;
	gleiche_disziplin: boolean;
	mannschaft: string;
	einsaetze: number[];
}

export interface EinsatzMitglied {
	vereinsmitglied_id: number;
	vorname: string;
	nachname: string;
	mannschaften_aktuell: string[];
	veranstaltungen: EinsatzVeranstaltung[];
}

export interface Mannschaftsmitglied {
	id: number;
	mannschaft_id: number;
	vereinsmitglied_id: number;
	vereinsmitglied_name: string;
	rueckennummer: number | null;
}

export interface CreateMannschaftsmitgliedData {
	vereinsmitglied_id: number;
	rueckennummer?: number | null;
}

// ── Durchführung ─────────────────────────────────────────────────────────────

export interface Passe {
	id: number;
	match_id: number;
	mannschaftsmitglied_id: number;
	vereinsmitglied_name: string;
	rueckennummer: number | null;
	lfd_nr: number;
	ringzahl_pfeil1: number | null;
	ringzahl_pfeil2: number | null;
}

export interface WettkampfMatch {
	id: number;
	wettkampftag_id: number;
	nr: number;
	begegnung: number;
	mannschaft_id: number | null;
	mannschaft_name: string | null;
	scheibennummer: number;
	satzpunkte: number | null;
	matchpunkte: number | null;
	strafpunkte_satz1: number;
	strafpunkte_satz2: number;
	strafpunkte_satz3: number;
	strafpunkte_satz4: number;
	strafpunkte_satz5: number;
	passen: Passe[];
	bracket_parent_home_id: number | null;
	bracket_parent_away_id: number | null;
	vorteil_heim: boolean | null;
	stechen_ausstehend: boolean;
}

export interface Begegnung {
	nr: number;
	begegnung: number;
	match_home: WettkampfMatch;
	match_away: WettkampfMatch;
}

export interface TabellenEintrag {
	position: number;
	mannschaft_id: number;
	mannschaft_name: string;
	verein_id: number;
	verein_name: string;
	matchpunkte: number;
	matchpunkte_neg: number;
	satzpunkte_netto: number;
	satzpunkte_pos: number;
	satzpunkte_neg: number;
	startposition: number | null;
	avg_set_score: number | null;
	hat_vorteil: boolean;
}

export interface PasseInput {
	mannschaftsmitglied_id: number;
	lfd_nr: number;
	ringzahl_pfeil1: number | null;
	ringzahl_pfeil2: number | null;
}

export interface MatchInput {
	id: number;
	strafpunkte_satz1: number;
	strafpunkte_satz2: number;
	strafpunkte_satz3: number;
	strafpunkte_satz4: number;
	strafpunkte_satz5: number;
	passen: PasseInput[];
	vorteil_heim?: boolean | null;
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
		if (sportjahr) params.set('sportjahr', String(sportjahr));
		if (includeAbgeschlossen) params.set('include_abgeschlossen', 'true');
		const query = params.toString();
		return client.get<Veranstaltung[]>(
			query ? `/veranstaltungen?${query}` : '/veranstaltungen',
			token
		);
	},
	listSportjahre: (token: string, includeAbgeschlossen = false) =>
		client.get<number[]>(
			includeAbgeschlossen
				? '/veranstaltungen/sportjahre?include_abgeschlossen=true'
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
		client.get<Wettkampftag[]>(`/wettkampftage?veranstaltung_id=${veranstaltungId}`, token),
	listAlleWettkampftage: (token: string) => client.get<Wettkampftag[]>('/wettkampftage', token),
	getWettkampftag: (token: string, id: number) =>
		client.get<Wettkampftag>(`/wettkampftage/${id}`, token),
	// veranstaltung_id wird im Body mitgeschickt (nicht in der URL), um den Routing-Konflikt
	// mit PATCH /wettkampftage/{id} zu vermeiden (gleiche URL-Pattern → Django gibt 405)
	createWettkampftag: (token: string, data: CreateWettkampftagData) =>
		client.post<Wettkampftag>('/wettkampftage', data, token),
	updateWettkampftag: (token: string, id: number, data: UpdateWettkampftagData) =>
		client.patch<Wettkampftag>(`/wettkampftage/${id}`, data, token),
	deleteWettkampftag: (token: string, id: number) => client.delete(`/wettkampftage/${id}`, token),
	getWettkampftagToken: (token: string, id: number) =>
		client.get<WettkampftagToken>(`/wettkampftage/${id}/token`, token),
	generateWettkampftagToken: (token: string, id: number) =>
		client.post<WettkampftagToken>(`/wettkampftage/${id}/token`, {}, token),
	deleteWettkampftagToken: (token: string, id: number) =>
		client.delete(`/wettkampftage/${id}/token`, token),

	// Mannschaften
	listMannschaften: (
		token: string,
		params: {
			verein_id?: number;
			sportjahr?: number;
			veranstaltung_id?: number;
			pool?: boolean;
		} = {}
	) => {
		const q = new URLSearchParams();
		if (params.verein_id) q.set('verein_id', String(params.verein_id));
		if (params.sportjahr) q.set('sportjahr', String(params.sportjahr));
		if (params.veranstaltung_id) q.set('veranstaltung_id', String(params.veranstaltung_id));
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
			{ quelle_mannschaft_id: quelleMannschaftId },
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
			`/veranstaltungen/${veranstaltungId}/vorjahres-mannschaften${gleichesJahr ? '?gleiches_jahr=true' : ''}`,
			token
		),
	getEinsatzuebersicht: (token: string, veranstaltungId: number) =>
		client.get<EinsatzMitglied[]>(`/veranstaltungen/${veranstaltungId}/einsatzuebersicht`, token),

	// Mannschaftsmitglieder
	listMitglieder: (token: string, mannschaftId: number) =>
		client.get<Mannschaftsmitglied[]>(`/mannschaften/${mannschaftId}/mitglieder`, token),
	addMitglied: (token: string, mannschaftId: number, data: CreateMannschaftsmitgliedData) =>
		client.post<Mannschaftsmitglied>(`/mannschaften/${mannschaftId}/mitglieder`, data, token),
	updateMitglied: (token: string, id: number, data: { rueckennummer?: number | null }) =>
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
		if (wettkampftagId !== undefined) params.set('wettkampftag_id', String(wettkampftagId));
		const qs = params.toString();
		return client.get<TabellenEintrag[]>(
			`/veranstaltungen/${veranstaltungId}/tabelle${qs ? `?${qs}` : ''}`,
			token
		);
	},
	setStartaufstellung: (token: string, veranstaltungId: number, mannschaftIds: number[]) =>
		client.post<TabellenEintrag[]>(
			`/veranstaltungen/${veranstaltungId}/tabelle/startaufstellung`,
			{ mannschaft_ids: mannschaftIds },
			token
		),

	// Manueller Tabellen-Vorteil (Issue #71)
	getVorteile: (token: string, wettkampftagId: number) =>
		client.get<number[]>(`/wettkampftage/${wettkampftagId}/vorteil`, token),
	setVorteil: (token: string, wettkampftagId: number, mannschaftId: number) =>
		client.post<void>(
			`/wettkampftage/${wettkampftagId}/vorteil`,
			{ mannschaft_id: mannschaftId },
			token
		),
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
