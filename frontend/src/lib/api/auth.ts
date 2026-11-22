import { apiClient } from './client';

export type BenachrichtigungsIntervall = 'SOFORT' | 'STUENDLICH' | 'TAEGLICH' | 'WOECHENTLICH';

export type RolleKey = 'ADMIN' | 'LIGALEITER' | 'SPORTLEITER' | 'AUSRICHTER';

export interface Rolle {
	key: RolleKey;
	label: string;
}

export interface RollenResponse {
	roles: Rolle[];
	last_role: RolleKey | null;
}

export type NotificationChannel = 'MAIL' | 'TELEGRAM';

export interface User {
	id: number;
	username: string;
	email: string;
	is_staff: boolean;
	groups: string[];
	permissions: string[];
	// Optional, da bestehende Test-Fixtures (schreibgeschützt) dieses Feld nicht kennen —
	// Backend liefert es real immer (Default 'SOFORT').
	notification_interval?: BenachrichtigungsIntervall;
	// Optional aus demselben Grund (Issue #37) — Backend liefert es real immer (Default false).
	only_new_messages?: boolean;
	// Issue #215 — optional wegen schreibgeschützter Test-Fixtures; Backend liefert es real immer.
	notification_channels?: NotificationChannel[];
	// Issue #215 — Zustellweg des Login-Codes; optional wegen Test-Fixtures, Backend liefert es immer.
	mfa_channel?: NotificationChannel;
	// Issue #112 — optional wegen schreibgeschützter Test-Fixtures; Backend liefert beides real immer.
	roles?: RolleKey[];
	last_role?: RolleKey | null;
}

export interface LoginResult {
	access?: string;
	mfa_required?: boolean;
	mfa_token?: string;
	method?: 'totp' | 'mail' | 'telegram';
}

export interface TOTPStatus {
	is_active: boolean;
}

export interface TOTPSetup {
	secret: string;
	provisioning_uri: string;
	qr_b64: string;
}

// Issue #85/#86 — Captcha ohne Dienstleister (Proof-of-Work).
export interface CaptchaChallenge {
	enabled: boolean;
	salt?: string;
	difficulty?: number;
	issued_at?: number;
	expires_at?: number;
	signature?: string;
}

export interface RegisterCaptcha {
	salt: string;
	difficulty: number;
	issued_at: number;
	expires_at: number;
	signature: string;
	nonce: string;
}

export const authApi = {
	login: (username: string, password: string) =>
		apiClient.post<LoginResult>('/auth/login', { username, password }),

	mfaVerify: (mfa_token: string, code: string) =>
		apiClient.post<{ access: string }>('/auth/mfa/verify', { mfa_token, code }),

	mfaResend: (mfa_token: string, channel?: NotificationChannel) =>
		apiClient.post<void>('/auth/mfa/resend', channel ? { mfa_token, channel } : { mfa_token }),

	cookieRefresh: () => apiClient.post<{ access: string }>('/auth/token-refresh', {}),

	cookieLogout: () => apiClient.post<void>('/auth/token-logout', {}),

	register: (
		username: string,
		email: string,
		password: string,
		password_confirm: string,
		club_name: string,
		club_number: string,
		region_id: number,
		captcha?: RegisterCaptcha | null,
		website?: string
	) =>
		apiClient.post<User>('/auth/register', {
			username,
			email,
			password,
			password_confirm,
			club_name,
			club_number,
			region_id,
			captcha: captcha ?? null,
			website: website ?? ''
		}),

	getCaptcha: () => apiClient.get<CaptchaChallenge>('/auth/captcha'),

	me: (token: string) => apiClient.get<User>('/auth/me', token),

	getRollen: (token: string) => apiClient.get<RollenResponse>('/auth/rollen', token),

	setAktiveRolle: (token: string, rolle: RolleKey) =>
		apiClient.put<RollenResponse>('/auth/aktive-rolle', { role: rolle }, token),

	totpStatus: (token: string) => apiClient.get<TOTPStatus>('/auth/mfa/totp', token),
	totpSetup: (token: string) => apiClient.post<TOTPSetup>('/auth/mfa/totp/setup', {}, token),
	totpConfirm: (token: string, code: string) =>
		apiClient.post<void>('/auth/mfa/totp/confirm', { code }, token),
	totpDelete: (token: string, current_password: string) =>
		apiClient.delete<void>('/auth/mfa/totp', token, { current_password }),

	// Issue #121 — Self-Service-Passwort-Reset.
	requestPasswordReset: (email: string) =>
		apiClient.post<void>('/auth/passwort-vergessen', { email }),
	validateResetToken: (token: string) =>
		apiClient.get<{ valid: boolean }>(`/auth/passwort-zuruecksetzen/${token}`),
	resetPassword: (token: string, newPassword: string, newPasswordConfirm: string) =>
		apiClient.post<void>(`/auth/passwort-zuruecksetzen/${token}`, {
			new_password: newPassword,
			new_password_confirm: newPasswordConfirm
		})
};
