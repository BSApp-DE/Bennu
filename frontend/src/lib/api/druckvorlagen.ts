import { apiClient as client } from './client';

export type DokumentTyp =
	| 'rueckennummern'
	| 'lizenzen'
	| 'setzliste'
	| 'bogenkontrollliste'
	| 'meldezettel'
	| 'ergebnisliste'
	| 'schusszettel'
	| 'urkunde';

export type Sichtbarkeit = 'privat' | 'oeffentlich';

export interface DruckVorlage {
	id: number;
	name: string;
	dokument_typ: DokumentTyp;
	sichtbarkeit: Sichtbarkeit;
	owner_id: number;
	template_json: Record<string, unknown>;
	ist_standard: boolean;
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

export const druckvorlagenApi = {
	list: (token: string, dokumentTyp?: DokumentTyp) =>
		client.get<DruckVorlage[]>(
			dokumentTyp ? `/druckvorlagen?dokument_typ=${dokumentTyp}` : '/druckvorlagen',
			token
		),
	get: (token: string, id: number) => client.get<DruckVorlage>(`/druckvorlagen/${id}`, token),
	create: (token: string, data: CreateDruckVorlageData) =>
		client.post<DruckVorlage>('/druckvorlagen', data, token),
	update: (token: string, id: number, data: UpdateDruckVorlageData) =>
		client.patch<DruckVorlage>(`/druckvorlagen/${id}`, data, token),
	delete: (token: string, id: number) => client.delete<void>(`/druckvorlagen/${id}`, token),
	duplizieren: (token: string, id: number) =>
		client.post<DruckVorlage>(`/druckvorlagen/${id}/duplizieren`, {}, token)
};
