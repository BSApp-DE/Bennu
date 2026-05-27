import { apiClient } from './client';

export interface User {
	id: number;
	username: string;
	email: string;
	is_staff: boolean;
	groups: string[];
	permissions: string[];
}

export const authApi = {
	login: (username: string, password: string) =>
		apiClient.post<{ access: string }>('/auth/login', { username, password }),

	cookieRefresh: () =>
		apiClient.post<{ access: string }>('/auth/token-refresh', {}),

	cookieLogout: () =>
		apiClient.post<void>('/auth/token-logout', {}),

	register: (username: string, email: string, password: string, password_confirm: string) =>
		apiClient.post<User>('/auth/register', { username, email, password, password_confirm }),

	me: (token: string) => apiClient.get<User>('/auth/me', token)
};
