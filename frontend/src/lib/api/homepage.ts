import { apiClient } from './client';

export type WidgetType = 'text_block' | 'naechste_wettkampftage' | 'news' | 'liga_berichte';

export interface HomepageWidget {
	id: string;
	type: WidgetType;
	// text_block
	title?: string;
	content?: string;
	cover_image_url?: string | null;
	// naechste_wettkampftage, news, liga_berichte (Anzahl der angezeigten Einträge)
	count?: number;
}

export interface WidgetTitelbild {
	widget_id: string;
	cover_image_url: string;
}

export interface HomepageConfig {
	widgets: HomepageWidget[];
}

export interface NaechsterWettkampftag {
	id: number;
	date: string;
	day_number: number;
	location_name: string;
	location_info: string;
	start_time: string;
	host_name: string | null;
	event_name: string;
	league_name: string;
	league_id: number;
	event_id: number;
	/** Landesverband der Liga (zur Unterscheidung gleichnamiger Ligen); null, wenn unbekannt */
	association_name: string | null;
}

export interface TerminLiga {
	id: number;
	name: string;
}

/** Ein Termintag der Startseite: alle Wettkampftage eines Datums (Issue #166) */
export interface NaechsterTerminTag {
	date: string;
	/** tatsächliche Zahl der Termine an diesem Datum */
	count: number;
	leagues: TerminLiga[];
	appointments: NaechsterWettkampftag[];
}

export interface NewsBeitragListItem {
	id: number;
	title: string;
	excerpt: string;
	published_on: string;
	image_url: string | null;
}

export interface NewsBeitragDetail extends NewsBeitragListItem {
	text: string;
}

export interface NewsBeitragAdmin extends NewsBeitragDetail {
	created_at: string;
}

export interface NewsBeitragPayload {
	title: string;
	text: string;
	published_on?: string;
}

// Issue #220/#222 — About-Zeitstrahl (Verwaltung, spiegelt AboutEntrySchema)
export interface AboutEntryAdmin {
	id: number;
	date: string;
	title: string;
	text: string;
	display: 'year' | 'month' | 'day';
}

export interface AboutEntryPayload {
	date: string;
	title: string;
	text: string;
}

export interface NewsBild {
	image_url: string;
}

export interface LigaBerichtListItem {
	id: number;
	title: string;
	excerpt: string;
	published_on: string;
	image_url: string | null;
	source: string;
	league_id: number;
	league_name: string;
}

export interface LigaBerichtDetail extends LigaBerichtListItem {
	text: string;
	source_url: string;
	/** Autor mit redaktioneller Verantwortung; leer bei Altberichten (Issue #157) */
	author: string;
}

export interface LigaBerichtAdmin {
	id: number;
	title: string;
	excerpt: string;
	published_on: string;
	image_url: string | null;
	source: string;
	league_id: number;
	league_name: string;
	text: string;
	source_url: string;
	created_at: string;
	created_by_name: string | null;
	last_edited_by_name: string | null;
	last_edited_at: string;
	teaser: string;
	author: string;
}

export interface LigaBerichtPayload {
	league_id: number;
	title: string;
	text: string;
	published_on?: string;
	teaser?: string;
	author?: string;
	source?: string;
	source_url?: string;
}

export const homepageApi = {
	getAboutVerwaltung: (token: string): Promise<AboutEntryAdmin[]> =>
		apiClient.get('/homepage/about/verwaltung', token),

	getAboutEntry: (token: string, id: number): Promise<AboutEntryAdmin> =>
		apiClient.get(`/homepage/about/verwaltung/${id}`, token),

	createAbout: (token: string, data: AboutEntryPayload): Promise<AboutEntryAdmin> =>
		apiClient.post('/homepage/about', data, token),

	updateAbout: (
		token: string,
		id: number,
		data: Partial<AboutEntryPayload>
	): Promise<AboutEntryAdmin> => apiClient.patch(`/homepage/about/${id}`, data, token),

	deleteAbout: (token: string, id: number): Promise<void> =>
		apiClient.delete(`/homepage/about/${id}`, token),

	getConfig: (): Promise<HomepageConfig> => apiClient.get('/homepage/config'),

	updateConfig: (token: string, config: HomepageConfig): Promise<HomepageConfig> =>
		apiClient.patch('/homepage/config', config, token),

	getNaechsteWettkampftage: (count = 5): Promise<NaechsterWettkampftag[]> =>
		apiClient.get(`/homepage/naechste-wettkampftage?count=${count}`),

	getNaechsteTermine: (tage = 5): Promise<NaechsterTerminTag[]> =>
		apiClient.get(`/homepage/naechste-termine?days=${tage}`),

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
		fd.append('image', file);
		return apiClient.uploadFile(`/homepage/news/${id}/bild`, fd, token);
	},

	deleteNewsBild: (token: string, id: number): Promise<void> =>
		apiClient.delete(`/homepage/news/${id}/bild`, token),

	getLigaBerichte: (limit = 3, ligaId?: number): Promise<LigaBerichtListItem[]> =>
		apiClient.get(
			`/homepage/liga-berichte?limit=${limit}${ligaId !== undefined ? `&league_id=${ligaId}` : ''}`
		),

	getAlleLigaBerichte: (ligaId?: number): Promise<LigaBerichtListItem[]> =>
		apiClient.get(
			`/homepage/liga-berichte/alle${ligaId !== undefined ? `?league_id=${ligaId}` : ''}`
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
		fd.append('image', file);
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
		fd.append('cover_image', file);
		return apiClient.uploadFile(`/homepage/config/widgets/${widgetId}/titelbild`, fd, token);
	},

	deleteWidgetTitelbild: (token: string, widgetId: string): Promise<void> =>
		apiClient.delete(`/homepage/config/widgets/${widgetId}/titelbild`, token)
};
