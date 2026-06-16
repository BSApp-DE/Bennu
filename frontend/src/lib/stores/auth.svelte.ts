import { goto } from '$app/navigation';
import { authApi, type User } from '$lib/api/auth';
import { setTokenRefresher, clearTokenRefresher } from '$lib/api/client';

class AuthStore {
	accessToken = $state<string | null>(null);
	user = $state<User | null>(null);
	loading = $state(false);
	initialized = $state(false);

	get isAuthenticated() {
		return this.accessToken !== null;
	}

	hasPermission(permission: string): boolean {
		return this.user?.permissions.includes(permission) ?? false;
	}

	hasGroup(group: string): boolean {
		return this.user?.groups.includes(group) ?? false;
	}

	async init() {
		try {
			// Access-Token lebt nur im Memory — bei jedem Seitenaufruf via Cookie erneuern.
			const ok = await this.tryRefresh();
			if (!ok) {
				this.clear();
			} else {
				setTokenRefresher(async () => {
					const refreshed = await this.tryRefresh();
					if (!refreshed) {
						this.clear();
						goto('/login');
						return null;
					}
					return this.accessToken;
				});
			}
		} finally {
			this.initialized = true;
		}
	}

	async tryRefresh(): Promise<boolean> {
		try {
			const { access } = await authApi.cookieRefresh();
			this.accessToken = access;
			this.user = await authApi.me(access);
			return true;
		} catch {
			return false;
		}
	}

	/**
	 * Gibt bei Erfolg null zurück, bei MFA-Anforderung { mfa_token, method }.
	 */
	async login(username: string, password: string): Promise<{ mfa_token: string; method: string } | null> {
		this.loading = true;
		try {
			const result = await authApi.login(username, password);
			if (result.mfa_required && result.mfa_token && result.method) {
				return { mfa_token: result.mfa_token, method: result.method };
			}
			const access = result.access!;
			this.accessToken = access;
			this.user = await authApi.me(access);
			return null;
		} finally {
			this.loading = false;
		}
	}

	async completeMfa(mfa_token: string, code: string) {
		this.loading = true;
		try {
			const { access } = await authApi.mfaVerify(mfa_token, code);
			this.accessToken = access;
			this.user = await authApi.me(access);
		} finally {
			this.loading = false;
		}
	}

	async register(username: string, email: string, password: string, passwordConfirm: string) {
		this.loading = true;
		try {
			return await authApi.register(username, email, password, passwordConfirm);
		} finally {
			this.loading = false;
		}
	}

	logout() {
		clearTokenRefresher();
		authApi.cookieLogout().catch(() => {});
		this.clear();
	}

	private clear() {
		this.accessToken = null;
		this.user = null;
	}
}

export const auth = new AuthStore();
