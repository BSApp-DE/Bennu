import { apiClient as client } from './client';

export type DokumentTyp =
	| 'rueckennummern'
	| 'lizenzen'
	| 'setzliste'
	| 'bogenkontrollliste'
	| 'meldezettel'
	| 'ergebnisliste'
	| 'schusszettel'
	| 'urkunde'
	| 'mannschaftsschild'
	| 'abrechnung'
	| 'finalbaum'
	| 'aushang';

export type Sichtbarkeit = 'privat' | 'oeffentlich';

export interface DruckVorlage {
	id: number;
	name: string;
	dokument_typ: DokumentTyp;
	sichtbarkeit: Sichtbarkeit;
	owner_id: number;
	template_json: Record<string, unknown>;
	ist_standard: boolean;
	// Nur gesetzt bei scope-bezogener Abfrage (DruckModal) — markiert die für die jeweilige
	// Veranstaltung hinterlegte Standardvorlage (Issue #116), Vorrang vor ist_standard.
	// Optional, da bestehende Test-Fixtures (schreibgeschützt) dieses Feld noch nicht kennen —
	// Backend liefert es real immer (Default false).
	ist_veranstaltung_standard?: boolean;
	erstellt_am: string;
	aktualisiert_am: string;
}

export interface CreateDruckVorlageData {
	name: string;
	dokument_typ: DokumentTyp;
	sichtbarkeit?: Sichtbarkeit;
	template_json: Record<string, unknown>;
}

export interface UpdateDruckVorlageData {
	name?: string;
	sichtbarkeit?: Sichtbarkeit;
	template_json?: Record<string, unknown>;
}

// Scope einer DruckModal-Anfrage — für Sportleiter/Ausrichter löst das Backend darüber die
// veranstaltungsbezogene Standardvorlage auf (Issue #95), statt die volle Liste zu liefern.
// Strukturell identisch zu `DruckScope` aus `$lib/pdf/print.ts` (bewusst nicht von dort
// importiert, da print.ts umgekehrt diese Datei importiert — Zirkelbezug vermeiden).
export type VorlagenScope = { type: 'mannschaft' | 'wettkampftag' | 'veranstaltung'; id: number };

export const druckvorlagenApi = {
	list: (token: string, dokumentTyp?: DokumentTyp, scope?: VorlagenScope) => {
		const q = new URLSearchParams();
		if (dokumentTyp) q.set('dokument_typ', dokumentTyp);
		if (scope) {
			q.set('scope_type', scope.type);
			q.set('scope_id', String(scope.id));
		}
		const qs = q.toString();
		return client.get<DruckVorlage[]>(`/druckvorlagen${qs ? `?${qs}` : ''}`, token);
	},
	get: (token: string, id: number) => client.get<DruckVorlage>(`/druckvorlagen/${id}`, token),
	create: (token: string, data: CreateDruckVorlageData) =>
		client.post<DruckVorlage>('/druckvorlagen', data, token),
	update: (token: string, id: number, data: UpdateDruckVorlageData) =>
		client.patch<DruckVorlage>(`/druckvorlagen/${id}`, data, token),
	delete: (token: string, id: number) => client.delete<void>(`/druckvorlagen/${id}`, token),
	duplizieren: (token: string, id: number) =>
		client.post<DruckVorlage>(`/druckvorlagen/${id}/duplizieren`, {}, token)
};
