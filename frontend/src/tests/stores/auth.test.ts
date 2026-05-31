import { describe, it, expect, vi, beforeEach } from 'vitest';

// Mock the auth API before importing the store
vi.mock('$lib/api/auth', () => ({
	authApi: {
		cookieRefresh: vi.fn(),
		me: vi.fn(),
		login: vi.fn(),
		mfaVerify: vi.fn(),
		mfaResend: vi.fn(),
		register: vi.fn(),
		cookieLogout: vi.fn()
	}
}));

import { auth } from '$lib/stores/auth.svelte';
import { authApi } from '$lib/api/auth';

const mockUser = {
	id: 1,
	username: 'testuser',
	email: 'test@example.com',
	groups: ['Ligaleiter'],
	permissions: ['wettkampf.view_liga'],
	is_staff: false
};

describe('AuthStore', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		auth.accessToken = null;
		auth.user = null;
		auth.initialized = false;
		auth.loading = false;
	});

	it('starts with empty state', () => {
		expect(auth.accessToken).toBeNull();
		expect(auth.user).toBeNull();
		expect(auth.isAuthenticated).toBe(false);
	});

	it('isAuthenticated is true when accessToken is set', () => {
		auth.accessToken = 'abc';
		expect(auth.isAuthenticated).toBe(true);
	});

	it('hasPermission returns true for known permission', () => {
		auth.user = mockUser;
		expect(auth.hasPermission('wettkampf.view_liga')).toBe(true);
	});

	it('hasPermission returns false for unknown permission', () => {
		auth.user = mockUser;
		expect(auth.hasPermission('wettkampf.delete_everything')).toBe(false);
	});

	it('hasPermission returns false when no user', () => {
		auth.user = null;
		expect(auth.hasPermission('wettkampf.view_liga')).toBe(false);
	});

	it('hasGroup returns true for matching group', () => {
		auth.user = mockUser;
		expect(auth.hasGroup('Ligaleiter')).toBe(true);
	});

	it('hasGroup returns false for non-matching group', () => {
		auth.user = mockUser;
		expect(auth.hasGroup('Admin')).toBe(false);
	});

	it('login sets accessToken and user', async () => {
		(authApi.login as ReturnType<typeof vi.fn>).mockResolvedValue({ access: 'token123' });
		(authApi.me as ReturnType<typeof vi.fn>).mockResolvedValue(mockUser);

		await auth.login('testuser', 'pw');

		expect(auth.accessToken).toBe('token123');
		expect(auth.user).toEqual(mockUser);
		expect(auth.loading).toBe(false);
	});

	it('logout clears state', () => {
		auth.accessToken = 'token';
		auth.user = mockUser;
		(authApi.cookieLogout as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);

		auth.logout();

		expect(auth.accessToken).toBeNull();
		expect(auth.user).toBeNull();
	});

	it('tryRefresh returns true on success', async () => {
		(authApi.cookieRefresh as ReturnType<typeof vi.fn>).mockResolvedValue({ access: 'newtoken' });
		(authApi.me as ReturnType<typeof vi.fn>).mockResolvedValue(mockUser);

		const result = await auth.tryRefresh();

		expect(result).toBe(true);
		expect(auth.accessToken).toBe('newtoken');
	});

	it('tryRefresh returns false on failure', async () => {
		(authApi.cookieRefresh as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('401'));

		const result = await auth.tryRefresh();

		expect(result).toBe(false);
	});

	it('login returns null when no MFA required', async () => {
		(authApi.login as ReturnType<typeof vi.fn>).mockResolvedValue({ access: 'token123' });
		(authApi.me as ReturnType<typeof vi.fn>).mockResolvedValue(mockUser);

		const result = await auth.login('testuser', 'pw');

		expect(result).toBeNull();
		expect(auth.accessToken).toBe('token123');
	});

	it('login returns mfa info when mfa_required', async () => {
		(authApi.login as ReturnType<typeof vi.fn>).mockResolvedValue({
			mfa_required: true,
			mfa_token: 'tok123',
			method: 'mail'
		});

		const result = await auth.login('testuser', 'pw');

		expect(result).toEqual({ mfa_token: 'tok123', method: 'mail' });
		expect(auth.accessToken).toBeNull();
		expect(auth.user).toBeNull();
	});

	it('completeMfa sets accessToken and user', async () => {
		(authApi.mfaVerify as ReturnType<typeof vi.fn>).mockResolvedValue({ access: 'mfatoken' });
		(authApi.me as ReturnType<typeof vi.fn>).mockResolvedValue(mockUser);

		await auth.completeMfa('tok123', '123456');

		expect(auth.accessToken).toBe('mfatoken');
		expect(auth.user).toEqual(mockUser);
		expect(auth.loading).toBe(false);
	});
});
