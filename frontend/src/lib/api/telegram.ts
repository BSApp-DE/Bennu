import { apiClient } from './client';

export interface TelegramLinkStatus {
	linked: boolean;
	bot_username: string | null;
}

export interface TelegramLinkToken {
	token: string;
	deep_link: string;
	expires_at: string;
}

export const telegramApi = {
	getStatus: (token: string) =>
		apiClient.get<TelegramLinkStatus>('/benachrichtigungen/telegram', token),

	createLinkToken: (token: string) =>
		apiClient.post<TelegramLinkToken>('/benachrichtigungen/telegram/link-token', {}, token),

	unlink: (token: string) => apiClient.delete<void>('/benachrichtigungen/telegram', token)
};
