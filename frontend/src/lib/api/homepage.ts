import { apiClient } from './client';

export type WidgetType = 'text_block' | 'naechste_wettkampftage';

export interface HomepageWidget {
	id: string;
	type: WidgetType;
	// text_block
	title?: string;
	content?: string;
	titelbild_url?: string | null;
	// naechste_wettkampftage
	count?: number;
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

export const homepageApi = {
	getConfig: (): Promise<HomepageConfig> => apiClient.get('/homepage/config'),

	updateConfig: (token: string, config: HomepageConfig): Promise<HomepageConfig> =>
		apiClient.patch('/homepage/config', config, token),

	getNaechsteWettkampftage: (count = 5): Promise<NaechsterWettkampftag[]> =>
		apiClient.get(`/homepage/naechste-wettkampftage?count=${count}`),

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
