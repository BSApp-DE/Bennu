import { authApi, type User } from '$lib/api/auth';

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
			if (!ok) this.clear();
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

	async login(username: string, password: string) {
		this.loading = true;
		try {
			const { access } = await authApi.login(username, password);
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
		authApi.cookieLogout().catch(() => {});
		this.clear();
	}

	private clear() {
		this.accessToken = null;
		this.user = null;
	}
}

export const auth = new AuthStore();
