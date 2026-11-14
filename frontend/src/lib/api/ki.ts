import { apiClient } from './client';

export interface KiOption {
	key: string;
	label: string;
}

export interface KiStatus {
	enabled: boolean;
	periode: 'tag' | 'woche' | 'monat' | null;
	periode_ende: string | null;
	/** 'eur' oder 'tokens' — je nach Konfiguration im Backend */
	budget_einheit: 'eur' | 'tokens' | null;
	budget_gesamt: number | null;
	budget_verbraucht: number | null;
	budget_rest: number | null;
	stile: KiOption[];
	umfaenge: KiOption[];
}

export interface KiEntwurfRequest {
	liga_id: number;
	/** Genau einer von beiden */
	veranstaltung_id?: number;
	wettkampftag_id?: number;
	stil: string;
	umfang: string;
	hinweise?: string;
	archiv: boolean;
	stilbeispiele: boolean;
}

export interface KiEntwurfResponse {
	/** Überschrift für das Titelfeld (reiner Text, kann leer sein) */
	titel: string;
	text_html: string;
	teaser: string;
	budget_einheit: 'eur' | 'tokens';
	budget_rest: number;
	input_tokens: number;
	output_tokens: number;
}

/** Inhalt von `APIError.data` bei HTTP 429 */
export interface KiLimitData {
	detail: string;
	grund: 'budget' | 'cooldown' | 'parallel';
	periode_ende: string | null;
	retry_after: number | null;
}

// Der API-Key und die LLM-URL liegen ausschließlich im Backend — das Frontend spricht nur
// mit der eigenen API.
export const kiApi = {
	getStatus: (token: string): Promise<KiStatus> => apiClient.get('/ki/status', token),

	createLigaBerichtEntwurf: (token: string, data: KiEntwurfRequest): Promise<KiEntwurfResponse> =>
		apiClient.post('/ki/liga-bericht-entwurf', data, token)
};
