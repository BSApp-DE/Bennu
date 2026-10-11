import { apiClient } from './client';

export type WidgetType = 'text_block' | 'naechste_wettkampftage' | 'news';

export interface HomepageWidget {
	id: string;
	type: WidgetType;
	// text_block
	title?: string;
	content?: string;
	titelbild_url?: string | null;
	// naechste_wettkampftage
	count?: number;
	// news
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

export const homepageApi = {
	getConfig: (): Promise<HomepageConfig> => apiClient.get('/homepage/config'),

	updateConfig: (token: string, config: HomepageConfig): Promise<HomepageConfig> =>
		apiClient.patch('/homepage/config', config, token),

	getNaechsteWettkampftage: (count = 5): Promise<NaechsterWettkampftag[]> =>
		apiClient.get(`/homepage/naechste-wettkampftage?count=${count}`),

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
