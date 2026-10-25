import { describe, it, expect, vi, beforeEach } from 'vitest';

// Issue #127 — Token-Refresher muss nach jedem Login-Pfad registriert sein, nicht nur nach init().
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
import { apiClient, clearTokenRefresher } from '$lib/api/client';

const mockFetch = vi.fn();
global.fetch = mockFetch;

const mockUser = {
	id: 1,
	username: 'testuser',
	email: 'test@example.com',
	groups: [],
	permissions: [],
	is_staff: false
};

function res(status: number, body: unknown = {}) {
	return { ok: status < 400, status, json: vi.fn().mockResolvedValue(body) };
}

/** 401 mit altem Token, 200 mit dem frisch refreshten Token. */
async function expectSilentRefresh() {
	mockFetch
		.mockResolvedValueOnce(res(401, { detail: 'Invalid token' }))
		.mockResolvedValueOnce(res(200, { ok: true }));
	(authApi.cookieRefresh as ReturnType<typeof vi.fn>).mockResolvedValue({ access: 'fresh' });

	const result = await apiClient.get('/data', auth.accessToken);

	expect(result).toEqual({ ok: true });
	expect(authApi.cookieRefresh).toHaveBeenCalledTimes(1);
	expect(mockFetch).toHaveBeenCalledTimes(2);
	expect(mockFetch.mock.calls[1][1].headers['Authorization']).toBe('Bearer fresh');
}

describe('AuthStore — Token-Refresher nach Login (Issue #127)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockFetch.mockReset();
		clearTokenRefresher();
		auth.accessToken = null;
		auth.user = null;
		auth.initialized = false;
		auth.loading = false;
		(authApi.me as ReturnType<typeof vi.fn>).mockResolvedValue(mockUser);
		(authApi.cookieLogout as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
	});

	it('login ohne MFA registriert den Refresher (ohne vorheriges init)', async () => {
		(authApi.login as ReturnType<typeof vi.fn>).mockResolvedValue({ access: 'old' });
		await auth.login('testuser', 'pw');
		await expectSilentRefresh();
	});

	it('completeMfa registriert den Refresher', async () => {
		(authApi.mfaVerify as ReturnType<typeof vi.fn>).mockResolvedValue({ access: 'old' });
		await auth.completeMfa('mfa-token', '123456');
		await expectSilentRefresh();
	});

	it('login nach logout im selben Lauf registriert den Refresher erneut', async () => {
		(authApi.login as ReturnType<typeof vi.fn>).mockResolvedValue({ access: 'old' });
		await auth.login('testuser', 'pw');
		auth.logout();
		await auth.login('testuser', 'pw');
		await expectSilentRefresh();
	});

	it('login mit MFA-Anforderung registriert noch keinen Refresher', async () => {
		(authApi.login as ReturnType<typeof vi.fn>).mockResolvedValue({
			mfa_required: true,
			mfa_token: 't',
			method: 'totp'
		});
		await auth.login('testuser', 'pw');
		mockFetch.mockResolvedValue(res(401, { detail: 'Invalid token' }));
		await expect(apiClient.get('/data', 'x')).rejects.toMatchObject({ status: 401 });
		expect(authApi.cookieRefresh).not.toHaveBeenCalled();
	});
});
