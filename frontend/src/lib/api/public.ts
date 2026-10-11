import { apiClient } from './client';
import type { TabellenEintrag } from './wettkampf';
import type { CaptchaChallenge, RegisterCaptcha } from './auth';

export type { TabellenEintrag };

export interface PublicLiga {
	id: number;
	name: string;
	disziplin_name: string;
	region_name: string;
	uebergeordnete_liga_id: number | null;
	logo_url: string | null;
}

export interface PublicWettkampftagDetail {
	id: number;
	tag: number;
	datum: string;
	ortsname: string;
	strasse: string;
	plz: string;
	ortsinfo: string;
	beginn: string;
	ausrichter_name: string | null;
}

export interface PublicVeranstaltungDetail {
	id: number;
	sportjahr: number;
	phase: number;
	wettkampftage: PublicWettkampftagDetail[];
}

export interface PublicLigaDatei {
	id: number;
	name: string;
	is_pdf: boolean;
}

export interface PublicLigaDetail {
	id: number;
	name: string;
	beschreibung: string;
	disziplin_name: string;
	region_name: string;
	uebergeordnete_liga_id: number | null;
	uebergeordnete_liga_name: string | null;
	logo_url: string | null;
	dateien: PublicLigaDatei[];
	aktuelle_veranstaltung: PublicVeranstaltungDetail | null;
	modus: number;
}

export interface BracketTeam {
	mannschaft_id: number | null;
	mannschaft_name: string | null;
	placeholder: string | null;
	satzpunkte: number | null;
	matchpunkte: number | null;
	ist_sieger: boolean;
}

export interface BracketMatch {
	match_id: number;
	nr: number;
	begegnung: number;
	heim: BracketTeam;
	gast: BracketTeam;
	stechen_ausstehend: boolean;
	bracket_parent_home_id: number | null;
	bracket_parent_away_id: number | null;
}

export interface BracketRund {
	nr: number;
	label: string;
	ist_f3_runde: boolean;
	matches: BracketMatch[];
}

export interface PublicBracket {
	liga_id: number;
	veranstaltung_id: number;
	groesse: number;
	runden: BracketRund[];
}

export interface PublicVeranstaltung {
	id: number;
	sportjahr: number;
	phase: number;
}

export interface PublicWettkampftag {
	id: number;
	tag: number;
	datum: string;
}

export interface PublicMannschaft {
	id: number;
	name: string;
}

export interface SchuetzeSchnitt {
	vereinsmitglied_id: number;
	name: string;
	rueckennummer: number | null;
	tag_schnitte: (number | null)[];
	saison_schnitt: number | null;
}

export interface SchuetzeSchnittAlle {
	vereinsmitglied_id: number;
	name: string;
	verein_name: string;
	tag_schnitte: (number | null)[];
	saison_schnitt: number | null;
}

export interface PfeilwertSatz {
	pfeil1: number | null;
	pfeil2: number | null;
}

export interface SchuetzePfeilwerteMatch {
	vereinsmitglied_id: number;
	name: string;
	rueckennummer: number | null;
	match_nr: number;
	saetze: PfeilwertSatz[];
	schnitt: number | null;
}

export interface BegegnungErgebnis {
	match_id: number;
	nr: number;
	begegnung: number;
	mannschaft_id: number | null;
	mannschaft_name: string | null;
	satz1: number | null;
	satz2: number | null;
	satz3: number | null;
	satz4: number | null;
	satz5: number | null;
	gegner_id: number | null;
	gegner_name: string | null;
	gegner_satz1: number | null;
	gegner_satz2: number | null;
	gegner_satz3: number | null;
	gegner_satz4: number | null;
	gegner_satz5: number | null;
	satzpunkte_heim: number | null;
	satzpunkte_gast: number | null;
	matchpunkte_heim: number | null;
	matchpunkte_gast: number | null;
}

// ── Match-Detail-Types ────────────────────────────────────────────────────────

export interface MatchSchuetze {
	vereinsmitglied_id: number;
	name: string;
	rueckennummer: number | null;
	passen: PfeilwertSatz[];
	schnitt: number | null;
}

export interface MatchTeam {
	mannschaft_id: number | null;
	mannschaft_name: string | null;
	scheibennummer: number;
	satzpunkte: number | null;
	matchpunkte: number | null;
	saetze: (number | null)[];
	strafpunkte: number[];
	schuetzen: MatchSchuetze[];
}

export interface PublicMatchDetail {
	match_id: number;
	nr: number;
	begegnung: number;
	wettkampftag_id: number;
	wettkampftag_tag: number;
	datum: string;
	liga_id: number;
	liga_name: string;
	heim: MatchTeam;
	gast: MatchTeam;
}

// ── Verein-Statistik-Types ────────────────────────────────────────────────────

export interface PublicRegion {
	id: number;
	name: string;
	kuerzel: string;
	parent_id: number | null;
	logo_url: string | null;
	/** Voller hierarchischer Kürzel-Präfix (z. B. für die Identifier-Vorschau bei der Registrierung). */
	kuerzel_volles: string;
}

export interface PublicVereinMannschaftVa {
	id: number;
	liga_name: string;
	saison: string;
}

export interface PublicVereinMannschaft {
	id: number;
	nummer: number;
	veranstaltung: PublicVereinMannschaftVa;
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
	gegruendet: number | null;
	mannschaften: PublicVereinMannschaft[];
}

export interface PublicMannschaftMitglied {
	id: number; // Vereinsmitglied.id
	vorname: string;
	nachname: string;
	rueckennummer: number | null;
}

export interface PublicMannschaftVerein {
	id: number;
	name: string;
}

export interface PublicMannschaftVeranstaltung {
	id: number;
	liga_name: string;
	saison: string;
}

export interface PublicMannschaftDetail {
	id: number;
	name: string;
	nummer: number;
	beschreibung: string;
	foto_url: string | null;
	verein: PublicMannschaftVerein;
	veranstaltung: PublicMannschaftVeranstaltung | null;
	mitglieder: PublicMannschaftMitglied[];
}

export interface PublicSchuetzeVerein {
	id: number;
	name: string;
}

export interface PublicSchuetzeStatistik {
	veranstaltung_id: number;
	liga_name: string;
	saison: string;
	schnitt: number | null;
}

export interface PublicSchuetzeDetail {
	id: number;
	vorname: string;
	nachname: string;
	bio: string;
	foto_url: string | null;
	verein: PublicSchuetzeVerein;
	statistiken: PublicSchuetzeStatistik[];
}

export interface VereinSchuetzeSchnitt {
	vereinsmitglied_id: number;
	name: string;
	disziplin_name: string;
	schnitte: Record<string, number>; // keys: sportjahr as string, e.g. "2025"
}

export interface VereinSchuetzenSchnittResponse {
	sportjahre: number[];
	schuetzen: VereinSchuetzeSchnitt[];
}

export interface VereinTabellenverlaufPunkt {
	tag: number;
	platz: number;
}

export interface VereinTabellenverlaufSerie {
	sportjahr: number;
	label: string;
	punkte: VereinTabellenverlaufPunkt[];
}

export interface VereinTabellenverlaufLiga {
	liga_id: number;
	liga_name: string;
	serien: VereinTabellenverlaufSerie[];
}

export interface PublicVersion {
	version: string;
	build_date: string | null;
}

// Issue #95/#96 — öffentliche Zugangsanfrage für Ligaleiter (spiegelt ZugangAnfrageSchema)
export interface ZugangAnfragePayload {
	name: string;
	email: string;
	telefon?: string | null;
	region: string;
	uebergeordnete_liga_id?: number | null;
	/** HTML aus dem RichTextEditor (serverseitig bereinigt) */
	nachricht: string;
	captcha: RegisterCaptcha | null;
	/** Honeypot — muss leer bleiben */
	website: string;
}

export const publicApi = {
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
			`/public/ligen/${ligaId}/bracket${veranstaltungId !== undefined ? `?veranstaltung_id=${veranstaltungId}` : ''}`
		),

	listVeranstaltungen: (ligaId: number) =>
		apiClient.get<PublicVeranstaltung[]>(`/public/veranstaltungen?liga_id=${ligaId}`),

	listWettkampftage: (veranstaltungId: number) =>
		apiClient.get<PublicWettkampftag[]>(
			`/public/wettkampftage?veranstaltung_id=${veranstaltungId}`
		),

	getTabelle: (veranstaltungId: number, beforeTag?: number) =>
		apiClient.get<TabellenEintrag[]>(
			`/public/tabelle/${veranstaltungId}${beforeTag !== undefined ? `?before_tag=${beforeTag}` : ''}`
		),

	getErgebnisse: (wettkampftagId: number) =>
		apiClient.get<BegegnungErgebnis[]>(`/public/ergebnisse/${wettkampftagId}`),

	listMannschaften: (veranstaltungId: number) =>
		apiClient.get<PublicMannschaft[]>(`/public/mannschaften?veranstaltung_id=${veranstaltungId}`),

	getMannschaftDetail: (mannschaftId: number) =>
		apiClient.get<PublicMannschaftDetail>(`/public/mannschaften/${mannschaftId}`),

	getStatistikSchnitte: (veranstaltungId: number, mannschaftId: number) =>
		apiClient.get<SchuetzeSchnitt[]>(
			`/public/statistik/schnitte?veranstaltung_id=${veranstaltungId}&mannschaft_id=${mannschaftId}`
		),

	getStatistikSchnitteAlle: (veranstaltungId: number) =>
		apiClient.get<SchuetzeSchnittAlle[]>(
			`/public/statistik/schnitte/alle?veranstaltung_id=${veranstaltungId}`
		),

	getStatistikPfeilwerte: (veranstaltungId: number, mannschaftId: number, wettkampftagId: number) =>
		apiClient.get<SchuetzePfeilwerteMatch[]>(
			`/public/statistik/pfeilwerte?veranstaltung_id=${veranstaltungId}&mannschaft_id=${mannschaftId}&wettkampftag_id=${wettkampftagId}`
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
	getUntersteRegionen: () => apiClient.get<PublicRegion[]>('/public/regionen?nur_unterste=true'),

	listVereine: () => apiClient.get<PublicVerein[]>('/public/vereine'),

	getVerein: (vereinId: number) => apiClient.get<PublicVerein>(`/public/vereine/${vereinId}`),

	getVereinSchuetzenSchnitt: (vereinId: number) =>
		apiClient.get<VereinSchuetzenSchnittResponse>(`/public/vereine/${vereinId}/schuetzen-schnitt`),

	getVereinTabellenverlauf: (vereinId: number) =>
		apiClient.get<VereinTabellenverlaufLiga[]>(`/public/vereine/${vereinId}/tabellenverlauf`),

	getMatchDetail: (matchId: number) =>
		apiClient.get<PublicMatchDetail>(`/public/matches/${matchId}`),

	getSchuetze: (mitgliedId: number) =>
		apiClient.get<PublicSchuetzeDetail>(`/public/schuetzen/${mitgliedId}`)
};
