import { apiClient } from './client';

export type WidgetType = 'text_block' | 'naechste_wettkampftage' | 'news' | 'liga_berichte';

export interface HomepageWidget {
	id: string;
	type: WidgetType;
	// text_block
	title?: string;
	content?: string;
	titelbild_url?: string | null;
	// naechste_wettkampftage
	count?: number;
	// news, liga_berichte
	anzahl?: number;
}

export interface WidgetTitelbild {
	widget_id: string;
	titelbild_url: string;
}

export interface HomepageConfig {
	widgets: HomepageWidget[];
}

export interface NaechsterWettkampftag {
	id: number;
	datum: string;
	tag: number;
	ortsname: string;
	ortsinfo: string;
	beginn: string;
	ausrichter_name: string | null;
	veranstaltung_name: string;
	liga_name: string;
	liga_id: number;
	veranstaltung_id: number;
}

export interface TerminLiga {
	id: number;
	name: string;
}

/** Ein Termintag der Startseite: alle Wettkampftage eines Datums (Issue #166) */
export interface NaechsterTerminTag {
	datum: string;
	/** tatsächliche Zahl der Termine an diesem Datum */
	anzahl: number;
	ligen: TerminLiga[];
	termine: NaechsterWettkampftag[];
}

export interface NewsBeitragListItem {
	id: number;
	titel: string;
	auszug: string;
	veroeffentlicht_am: string;
	bild_url: string | null;
}

export interface NewsBeitragDetail extends NewsBeitragListItem {
	text: string;
}

export interface NewsBeitragAdmin extends NewsBeitragDetail {
	erstellt_am: string;
}

export interface NewsBeitragPayload {
	titel: string;
	text: string;
	veroeffentlicht_am?: string;
}

export interface NewsBild {
	bild_url: string;
}

export interface LigaBerichtListItem {
	id: number;
	titel: string;
	auszug: string;
	veroeffentlicht_am: string;
	bild_url: string | null;
	quelle: string;
	liga_id: number;
	liga_name: string;
}

export interface LigaBerichtDetail extends LigaBerichtListItem {
	text: string;
	quelle_url: string;
	/** Autor mit redaktioneller Verantwortung; leer bei Altberichten (Issue #157) */
	autor: string;
}

export interface LigaBerichtAdmin {
	id: number;
	titel: string;
	auszug: string;
	veroeffentlicht_am: string;
	bild_url: string | null;
	quelle: string;
	liga_id: number;
	liga_name: string;
	text: string;
	quelle_url: string;
	erstellt_am: string;
	erstellt_von_name: string | null;
	zuletzt_bearbeitet_von_name: string | null;
	zuletzt_bearbeitet_am: string;
	teaser: string;
	autor: string;
}

export interface LigaBerichtPayload {
	liga_id: number;
	titel: string;
	text: string;
	veroeffentlicht_am?: string;
	teaser?: string;
	autor?: string;
	quelle?: string;
	quelle_url?: string;
}

export const homepageApi = {
	getConfig: (): Promise<HomepageConfig> => apiClient.get('/homepage/config'),

	updateConfig: (token: string, config: HomepageConfig): Promise<HomepageConfig> =>
		apiClient.patch('/homepage/config', config, token),

	getNaechsteWettkampftage: (count = 5): Promise<NaechsterWettkampftag[]> =>
		apiClient.get(`/homepage/naechste-wettkampftage?count=${count}`),

	getNaechsteTermine: (tage = 5): Promise<NaechsterTerminTag[]> =>
		apiClient.get(`/homepage/naechste-termine?tage=${tage}`),

	getNews: (limit = 3): Promise<NewsBeitragListItem[]> =>
		apiClient.get(`/homepage/news?limit=${limit}`),

	getAlleNews: (): Promise<NewsBeitragListItem[]> => apiClient.get('/homepage/news/alle'),

	getNewsBeitrag: (id: number): Promise<NewsBeitragDetail> => apiClient.get(`/homepage/news/${id}`),

	getNewsVerwaltung: (token: string): Promise<NewsBeitragAdmin[]> =>
		apiClient.get('/homepage/news/verwaltung', token),

	createNews: (token: string, data: NewsBeitragPayload): Promise<NewsBeitragAdmin> =>
		apiClient.post('/homepage/news', data, token),

	updateNews: (
		token: string,
		id: number,
		data: Partial<NewsBeitragPayload>
	): Promise<NewsBeitragAdmin> => apiClient.patch(`/homepage/news/${id}`, data, token),

	deleteNews: (token: string, id: number): Promise<void> =>
		apiClient.delete(`/homepage/news/${id}`, token),

	uploadNewsBild: (token: string, id: number, file: File): Promise<NewsBild> => {
		const fd = new FormData();
		fd.append('bild', file);
		return apiClient.uploadFile(`/homepage/news/${id}/bild`, fd, token);
	},

	deleteNewsBild: (token: string, id: number): Promise<void> =>
		apiClient.delete(`/homepage/news/${id}/bild`, token),

	getLigaBerichte: (limit = 3, ligaId?: number): Promise<LigaBerichtListItem[]> =>
		apiClient.get(
			`/homepage/liga-berichte?limit=${limit}${ligaId !== undefined ? `&liga_id=${ligaId}` : ''}`
		),

	getAlleLigaBerichte: (ligaId?: number): Promise<LigaBerichtListItem[]> =>
		apiClient.get(
			`/homepage/liga-berichte/alle${ligaId !== undefined ? `?liga_id=${ligaId}` : ''}`
		),

	getLigaBericht: (id: number): Promise<LigaBerichtDetail> =>
		apiClient.get(`/homepage/liga-berichte/${id}`),

	getLigaBerichteVerwaltung: (token: string): Promise<LigaBerichtAdmin[]> =>
		apiClient.get('/homepage/liga-berichte/verwaltung', token),

	createLigaBericht: (token: string, data: LigaBerichtPayload): Promise<LigaBerichtAdmin> =>
		apiClient.post('/homepage/liga-berichte', data, token),

	updateLigaBericht: (
		token: string,
		id: number,
		data: Partial<LigaBerichtPayload>
	): Promise<LigaBerichtAdmin> => apiClient.patch(`/homepage/liga-berichte/${id}`, data, token),

	deleteLigaBericht: (token: string, id: number): Promise<void> =>
		apiClient.delete(`/homepage/liga-berichte/${id}`, token),

	uploadLigaBerichtBild: (token: string, id: number, file: File): Promise<NewsBild> => {
		const fd = new FormData();
		fd.append('bild', file);
		return apiClient.uploadFile(`/homepage/liga-berichte/${id}/bild`, fd, token);
	},

	deleteLigaBerichtBild: (token: string, id: number): Promise<void> =>
		apiClient.delete(`/homepage/liga-berichte/${id}/bild`, token),

	uploadWidgetTitelbild: (
		token: string,
		widgetId: string,
		file: File
	): Promise<WidgetTitelbild> => {
		const fd = new FormData();
		fd.append('titelbild', file);
		return apiClient.uploadFile(`/homepage/config/widgets/${widgetId}/titelbild`, fd, token);
	},

	deleteWidgetTitelbild: (token: string, widgetId: string): Promise<void> =>
		apiClient.delete(`/homepage/config/widgets/${widgetId}/titelbild`, token)
};
