import { apiClient } from './client';

export type BenachrichtigungsIntervall = 'SOFORT' | 'STUENDLICH' | 'TAEGLICH' | 'WOECHENTLICH';

export interface Nachricht {
	id: number;
	sender_id: number | null;
	sender_username: string | null;
	recipient_id: number | null;
	recipient_username: string | null;
	subject: string;
	text: string;
	parent_id: number | null;
	broadcast_group: string | null;
	read_at: string | null;
	created_at: string;
}

export interface NachrichtDetail extends Nachricht {
	thread: Nachricht[];
	broadcast_count: number;
}

export interface NachrichtCreate {
	// Genau eines von beiden angeben (Backend validiert das) — recipient_ids ist die
	// Mehrfachempfänger-Variante für Ligaleiter/Admin (Issue #122).
	recipient_id?: number | 'admins';
	recipient_ids?: number[];
	subject: string;
	text: string;
	parent_id?: number | null;
}

export interface BroadcastCreate {
	event_id: number;
	subject: string;
	text: string;
}

export interface BroadcastResponse {
	count: number;
	broadcast_group: string;
}

export type EmpfaengerRolle = 'ligaleiter' | 'ausrichter' | 'sportleiter';

export interface EmpfaengerOption {
	id: number;
	username: string;
	// Issue #144 — für Anzeige "Username (Verein)" bzw. "Username (Ligaleiter)" und den
	// Rollenfilter. Optional, damit bestehende Mocks ohne diese Felder (Tests) weiter
	// typkompatibel bleiben.
	clubs?: string[];
	role?: EmpfaengerRolle | null;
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
			`/nachrichten/verein-empfaenger?club_id=${vereinId}&role=${rolle}`,
			token
		),

	ungelesenAnzahl: (token: string) =>
		apiClient.get<{ count: number }>('/nachrichten/ungelesen-anzahl', token)
};
