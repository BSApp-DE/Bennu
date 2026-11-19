import { apiClient } from './client';

export interface KiOption {
	key: string;
	label: string;
}

export interface KiStatus {
	enabled: boolean;
	period: 'tag' | 'woche' | 'monat' | null;
	period_end: string | null;
	/** 'eur' oder 'tokens' — je nach Konfiguration im Backend */
	budget_unit: 'eur' | 'tokens' | null;
	budget_total: number | null;
	budget_used: number | null;
	budget_remaining: number | null;
	styles: KiOption[];
	lengths: KiOption[];
}

export interface KiEntwurfRequest {
	league_id: number;
	/** Genau einer von beiden */
	event_id?: number;
	match_day_id?: number;
	style: string;
	length: string;
	notes?: string;
	archive: boolean;
	style_examples: boolean;
}

export interface KiEntwurfResponse {
	/** Überschrift für das Titelfeld (reiner Text, kann leer sein) */
	title: string;
	text_html: string;
	teaser: string;
	budget_unit: 'eur' | 'tokens';
	budget_remaining: number;
	input_tokens: number;
	output_tokens: number;
}

/** Inhalt von `APIError.data` bei HTTP 429 */
export interface KiLimitData {
	detail: string;
	reason: 'budget' | 'cooldown' | 'parallel';
	period_end: string | null;
	retry_after: number | null;
}

// Der API-Key und die LLM-URL liegen ausschließlich im Backend — das Frontend spricht nur
// mit der eigenen API.
export const kiApi = {
	getStatus: (token: string): Promise<KiStatus> => apiClient.get('/ki/status', token),

	createLigaBerichtEntwurf: (token: string, data: KiEntwurfRequest): Promise<KiEntwurfResponse> =>
		apiClient.post('/ki/liga-bericht-entwurf', data, token)
};
