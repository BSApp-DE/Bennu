import { apiClient as client } from './client';

export interface AppSettings {
	aktuelles_sportjahr: number;
}

export interface AppSettingItem {
	key: string;
	value: string | null; // null bei Secrets
	is_secret: boolean;
	is_set: boolean; // ob ein Wert vorhanden ist (bei Secrets immer true/false, Wert nie sichtbar)
}

export interface BulkUpdateItem {
	key: string;
	value: string;
	is_secret: boolean;
}

export const einstellungenApi = {
	get: (token: string) => client.get<AppSettings>('/einstellungen', token),

	update: (token: string, data: Partial<AppSettings>) =>
		client.patch<AppSettings>('/einstellungen', data, token),

	listAll: (token: string) => client.get<AppSettingItem[]>('/einstellungen/alle', token),

	updateAll: (token: string, settings: BulkUpdateItem[]) =>
		client.patch<AppSettingItem[]>('/einstellungen/alle', { settings }, token),
};
