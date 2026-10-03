import { apiClient } from './client';

export interface AdminUser {
	id: number;
	username: string;
	email: string;
	is_staff: boolean;
	is_active: boolean;
	groups: string[]; // role names
	totp_active: boolean;
}

export interface AdminPermission {
	id: number;
	name: string;
	codename: string;
	app_label: string;
}

export interface AdminRole {
	id: number;
	name: string;
	permissions: AdminPermission[];
}

export interface UpdateUserData {
	is_staff?: boolean;
	is_active?: boolean;
	groups?: number[];
}

export interface CreateUserData {
	username: string;
	email: string;
	password: string;
	is_staff: boolean;
	is_active: boolean;
	groups: number[];
}

export interface CreateRoleData {
	name: string;
	permissions: number[];
}

export interface UpdateRoleData {
	name?: string;
	permissions?: number[];
}

export interface BenutzerAenderung {
	id: number;
	zeitpunkt: string;
	benutzer_id: number | null;
	benutzer_name: string;
	benutzer_geloescht: boolean;
	akteur_name: string;
	aktion: string;
	verein_id: number | null;
	verein_name: string;
	rolle: string;
	details: Record<string, unknown>;
}

export interface BenutzerHistorie {
	items: BenutzerAenderung[];
	total: number;
}

export interface BenutzerHistorieParams {
	benutzer_id?: number;
	suche?: string;
	aktion?: string;
	verein_id?: number;
	limit?: number;
	offset?: number;
}

export const adminApi = {
	listUsers: (token: string) => apiClient.get<AdminUser[]>('/users', token),

	listUsersByGroup: (token: string, group: string) =>
		apiClient.get<AdminUser[]>(`/users?group=${encodeURIComponent(group)}`, token),

	createUser: (token: string, data: CreateUserData) =>
		apiClient.post<AdminUser>('/users', data, token),

	updateUser: (token: string, userId: number, data: UpdateUserData) =>
		apiClient.patch<AdminUser>(`/users/${userId}`, data, token),

	deleteUser: (token: string, userId: number) => apiClient.delete<void>(`/users/${userId}`, token),

	resetUserTotp: (token: string, userId: number) =>
		apiClient.delete<void>(`/users/${userId}/totp`, token),

	getBenutzerHistorie: (token: string, params: BenutzerHistorieParams = {}) => {
		const query = new URLSearchParams();
		for (const [key, value] of Object.entries(params)) {
			if (value !== undefined && value !== null && value !== '') query.set(key, String(value));
		}
		const qs = query.toString();
		return apiClient.get<BenutzerHistorie>(`/users/historie${qs ? `?${qs}` : ''}`, token);
	},

	listRoles: (token: string) => apiClient.get<AdminRole[]>('/groups', token),

	createRole: (token: string, data: CreateRoleData) =>
		apiClient.post<AdminRole>('/groups', data, token),

	updateRole: (token: string, roleId: number, data: UpdateRoleData) =>
		apiClient.patch<AdminRole>(`/groups/${roleId}`, data, token),

	deleteRole: (token: string, roleId: number) => apiClient.delete<void>(`/groups/${roleId}`, token),

	listPermissions: (token: string) => apiClient.get<AdminPermission[]>('/permissions', token)
};
