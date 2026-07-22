import { apiClient } from './client';

export type BenachrichtigungsIntervall = 'SOFORT' | 'STUENDLICH' | 'TAEGLICH' | 'WOECHENTLICH';

export interface Nachricht {
	id: number;
	sender_id: number | null;
	sender_username: string | null;
	empfaenger_id: number | null;
	empfaenger_username: string | null;
	betreff: string;
	text: string;
	parent_id: number | null;
	broadcast_gruppe: string | null;
	gelesen_am: string | null;
	erstellt_am: string;
}

export interface NachrichtDetail extends Nachricht {
	thread: Nachricht[];
	broadcast_anzahl: number;
}

export interface NachrichtCreate {
	// Genau eines von beiden angeben (Backend validiert das) — empfaenger_ids ist die
	// Mehrfachempfänger-Variante für Ligaleiter/Admin (Issue #122).
	empfaenger_id?: number | 'admins';
	empfaenger_ids?: number[];
	betreff: string;
	text: string;
	parent_id?: number | null;
}

export interface BroadcastCreate {
	veranstaltung_id: number;
	betreff: string;
	text: string;
}

export interface BroadcastResponse {
	anzahl: number;
	broadcast_gruppe: string;
}

export type EmpfaengerRolle = 'ligaleiter' | 'ausrichter' | 'sportleiter';

export interface EmpfaengerOption {
	id: number;
	username: string;
	// Issue #144 — für Anzeige "Username (Verein)" bzw. "Username (Ligaleiter)" und den
	// Rollenfilter. Optional, damit bestehende Mocks ohne diese Felder (Tests) weiter
	// typkompatibel bleiben.
	vereine?: string[];
	rolle?: EmpfaengerRolle | null;
}

export const nachrichtenApi = {
	list: (token: string) => apiClient.get<Nachricht[]>('/nachrichten', token),

	get: (token: string, id: number) => apiClient.get<NachrichtDetail>(`/nachrichten/${id}`, token),

	create: (token: string, data: NachrichtCreate) =>
		apiClient.post<Nachricht>('/nachrichten', data, token),

	broadcast: (token: string, data: BroadcastCreate) =>
		apiClient.post<BroadcastResponse>('/nachrichten/broadcast', data, token),

	markiereGelesen: (token: string, id: number) =>
		apiClient.patch<Nachricht>(`/nachrichten/${id}/gelesen`, {}, token),

	empfaengerOptionen: (token: string) =>
		apiClient.get<EmpfaengerOption[]>('/nachrichten/empfaenger-optionen', token),

	vereinEmpfaenger: (token: string, vereinId: number, rolle: 'sportleiter' | 'ausrichter') =>
		apiClient.get<EmpfaengerOption[]>(
			`/nachrichten/verein-empfaenger?verein_id=${vereinId}&rolle=${rolle}`,
			token
		),

	ungelesenAnzahl: (token: string) =>
		apiClient.get<{ anzahl: number }>('/nachrichten/ungelesen-anzahl', token)
};
