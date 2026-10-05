import { apiClient } from './client';

export interface Region {
	id: number;
	region_name: string;
	region_kuerzel: string;
	region_kuerzel_volles: string;
	region_typ: string;
	region_uebergeordnet: number | null;
	logo_url: string | null;
}

export interface RegionCreateData {
	region_name: string;
	region_kuerzel: string;
	region_typ: string;
	region_uebergeordnet?: number | null;
}

export interface RegionUpdateData {
	region_name?: string;
	region_kuerzel?: string;
	region_typ?: string;
	region_uebergeordnet?: number | null;
}

export interface Verein {
	id: number;
	name: string;
	identifier: string;
	region_id: number;
	region_name: string;
	region_kuerzel_volles: string;
	website: string;
	description: string;
	email: string;
	gegruendet: number | null;
	logo_url: string | null;
}

export interface CreateVereinData {
	name: string;
	identifier: string;
	region_id: number;
	website?: string;
	description?: string;
	email?: string;
	gegruendet?: number | null;
}

export interface UpdateVereinData {
	name?: string;
	identifier?: string;
	region_id?: number;
	website?: string;
	description?: string;
	email?: string;
	gegruendet?: number | null;
}

export interface Vereinsmitglied {
	id: number;
	vorname: string;
	nachname: string;
	geburtsjahr: number; // Datensparsamkeit (Issue #91): nur das Jahr, 1900 bis aktuelles Jahr
	nationalitaet: string; // ISO-2
	mitgliedsnummer: string;
	verein_id: number;
	verein_name: string;
	beitrittsdatum: string; // YYYY-MM-DD
	bio: string;
	foto_url: string | null;
	user_id: number | null;
	/** DSGVO-Status (Issue #92): gesetzt, sobald das Mitglied per Löschen anonymisiert wurde. */
	dsgvo_geloescht_am: string | null;
	/** Gesetzt, sobald auch Vor- und Nachname überschrieben wurden (zweiter Löschschritt). */
	vollstaendig_anonymisiert_am: string | null;
}

export interface CreateVereinsmitgliedData {
	vorname: string;
	nachname: string;
	geburtsjahr: number;
	nationalitaet: string;
	mitgliedsnummer: string;
	verein_id: number;
	beitrittsdatum: string;
}

export interface EinladungResult {
	status: 'zugeordnet' | 'eingeladen';
	message: string;
}

export interface EinladungInfo {
	email: string;
	verein_name: string;
	rolle: string;
}

export interface VereinBenutzer {
	id: number;
	username: string;
	email: string;
	groups: string[];
}

export interface VereinsEinladung {
	id: number;
	email: string;
	rolle: string;
	erstellt_am: string;
}

export interface UpdateVereinsmitgliedData {
	vorname?: string;
	nachname?: string;
	geburtsjahr?: number;
	nationalitaet?: string;
	mitgliedsnummer?: string;
	verein_id?: number;
	beitrittsdatum?: string;
	bio?: string;
}

export const vereineApi = {
	listRegionen: (token: string, params: { nur_unterste?: boolean } = {}) => {
		const q = new URLSearchParams();
		if (params.nur_unterste) q.set('nur_unterste', 'true');
		const qs = q.toString();
		return apiClient.get<Region[]>(`/regionen${qs ? `?${qs}` : ''}`, token);
	},

	createRegion: (token: string, data: RegionCreateData) =>
		apiClient.post<Region>('/regionen', data, token),

	updateRegion: (token: string, id: number, data: RegionUpdateData) =>
		apiClient.patch<Region>(`/regionen/${id}`, data, token),

	deleteRegion: (token: string, id: number) => apiClient.delete<void>(`/regionen/${id}`, token),

	listVereine: (token: string) => apiClient.get<Verein[]>('/vereine', token),

	getVerein: (token: string, id: number) => apiClient.get<Verein>(`/vereine/${id}`, token),

	createVerein: (token: string, data: CreateVereinData) =>
		apiClient.post<Verein>('/vereine', data, token),

	updateVerein: (token: string, id: number, data: UpdateVereinData) =>
		apiClient.patch<Verein>(`/vereine/${id}`, data, token),

	deleteVerein: (token: string, id: number) => apiClient.delete<void>(`/vereine/${id}`, token),

	listMitglieder: (token: string, vereinId?: number) =>
		apiClient.get<Vereinsmitglied[]>(
			vereinId ? `/mitglieder?verein_id=${vereinId}` : '/mitglieder',
			token
		),

	getMitglied: (token: string, id: number) =>
		apiClient.get<Vereinsmitglied>(`/mitglieder/${id}`, token),

	createMitglied: (token: string, data: CreateVereinsmitgliedData) =>
		apiClient.post<Vereinsmitglied>('/mitglieder', data, token),

	updateMitglied: (token: string, id: number, data: UpdateVereinsmitgliedData) =>
		apiClient.patch<Vereinsmitglied>(`/mitglieder/${id}`, data, token),

	/** Zweiter DSGVO-Löschschritt (Issue #92): überschreibt Vor-/Nachname, nicht rückgängig zu machen. */
	anonymisiereMitglied: (token: string, id: number) =>
		apiClient.post<Vereinsmitglied>(`/mitglieder/${id}/anonymisieren`, {}, token),

	deleteMitglied: (token: string, id: number) =>
		apiClient.delete<{ status: string; message: string } | undefined>(`/mitglieder/${id}`, token),

	uploadMitgliedFoto: (token: string, mitgliedId: number, file: File) => {
		const fd = new FormData();
		fd.append('foto', file);
		return apiClient.uploadFile<Vereinsmitglied>(`/mitglieder/${mitgliedId}/foto`, fd, token);
	},

	deleteMitgliedFoto: (token: string, mitgliedId: number) =>
		apiClient.delete<void>(`/mitglieder/${mitgliedId}/foto`, token),

	uploadRegionLogo: (token: string, regionId: number, file: File) => {
		const fd = new FormData();
		fd.append('logo', file);
		return apiClient.uploadFile<Region>(`/regionen/${regionId}/logo`, fd, token);
	},

	deleteRegionLogo: (token: string, regionId: number) =>
		apiClient.delete<void>(`/regionen/${regionId}/logo`, token),

	uploadLogo: (token: string, vereinId: number, file: File) => {
		const fd = new FormData();
		fd.append('logo', file);
		return apiClient.uploadFile<Verein>(`/vereine/${vereinId}/logo`, fd, token);
	},

	deleteLogo: (token: string, vereinId: number) =>
		apiClient.delete<void>(`/vereine/${vereinId}/logo`, token),

	listVereinBenutzer: (token: string, vereinId: number) =>
		apiClient.get<VereinBenutzer[]>(`/vereine/${vereinId}/benutzer`, token),

	addVereinBenutzer: (token: string, vereinId: number, userId: number) =>
		apiClient.post<void>(`/vereine/${vereinId}/benutzer/${userId}`, {}, token),

	removeVereinBenutzer: (token: string, vereinId: number, userId: number) =>
		apiClient.delete<void>(`/vereine/${vereinId}/benutzer/${userId}`, token),

	einladen: (token: string, vereinId: number, email: string, rolle: string) =>
		apiClient.post<EinladungResult>(`/vereine/${vereinId}/einladen`, { email, rolle }, token),

	listVereinEinladungen: (token: string, vereinId: number) =>
		apiClient.get<VereinsEinladung[]>(`/vereine/${vereinId}/einladungen`, token),

	widerrufeEinladung: (token: string, vereinId: number, einladungId: number) =>
		apiClient.delete<void>(`/vereine/${vereinId}/einladungen/${einladungId}`, token),

	getEinladung: (token: string) => apiClient.get<EinladungInfo>(`/auth/einladung/${token}`),

	registerViaEinladung: (
		token: string,
		data: { username: string; password: string; password_confirm: string }
	) =>
		apiClient.post<{ id: number; username: string; email: string }>(
			`/auth/einladung/${token}/registrieren`,
			data
		)
};
