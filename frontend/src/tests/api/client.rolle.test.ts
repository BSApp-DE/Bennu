import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import {
	apiClient,
	setActiveRole,
	setRoleInvalidHandler,
	setTokenRefresher,
	clearTokenRefresher
} from '$lib/api/client';

// Issue #112 — X-Active-Role im API-Client.
const mockFetch = vi.fn();
global.fetch = mockFetch;

function res(status: number, body: unknown = {}) {
	return { ok: status < 400, status, json: vi.fn().mockResolvedValue(body) };
}

const headersOf = (call: number) => mockFetch.mock.calls[call][1].headers as Record<string, string>;

describe('apiClient — X-Active-Role', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockFetch.mockResolvedValue(res(200));
		setActiveRole('SPORTLEITER');
	});
	afterEach(() => {
		setActiveRole(null);
		setRoleInvalidHandler(null);
		clearTokenRefresher();
	});

	it('sendet den Header bei authentifizierten Requests', async () => {
		await apiClient.get('/data', 'tok');
		expect(headersOf(0)['X-Active-Role']).toBe('SPORTLEITER');
		await apiClient.post('/data', {}, 'tok');
		await apiClient.patch('/data', {}, 'tok');
		await apiClient.put('/data', {}, 'tok');
		await apiClient.delete('/data', 'tok');
		for (let i = 1; i < 5; i++) expect(headersOf(i)['X-Active-Role']).toBe('SPORTLEITER');
	});

	it('sendet den Header bei Uploads', async () => {
		await apiClient.uploadFile('/upload', new FormData(), 'tok');
		expect(headersOf(0)['X-Active-Role']).toBe('SPORTLEITER');
	});

	it('sendet den Header nicht ohne Token (öffentlich, Login, MFA, Refresh)', async () => {
		await apiClient.get('/public/tabelle');
		await apiClient.post('/auth/login', {});
		await apiClient.post('/auth/mfa/verify', {});
		await apiClient.post('/auth/token-refresh', {});
		for (let i = 0; i < 4; i++) expect(headersOf(i)['X-Active-Role']).toBeUndefined();
	});

	it('sendet den Header nicht an /auth/rollen und /auth/aktive-rolle', async () => {
		await apiClient.get('/auth/rollen', 'tok');
		await apiClient.put('/auth/aktive-rolle', { rolle: 'X' }, 'tok');
		expect(headersOf(0)['X-Active-Role']).toBeUndefined();
		expect(headersOf(1)['X-Active-Role']).toBeUndefined();
	});

	it('sendet ohne aktive Rolle keinen Header', async () => {
		setActiveRole(null);
		await apiClient.get('/data', 'tok');
		expect(headersOf(0)['X-Active-Role']).toBeUndefined();
	});

	it('behält den Header beim Retry nach 401-Refresh', async () => {
		setTokenRefresher(async () => 'fresh');
		mockFetch.mockResolvedValueOnce(res(401)).mockResolvedValueOnce(res(200, { ok: true }));
		await apiClient.get('/data', 'old');
		expect(headersOf(1)['Authorization']).toBe('Bearer fresh');
		expect(headersOf(1)['X-Active-Role']).toBe('SPORTLEITER');
	});
});

describe('apiClient — 403 durch ungültige Rolle', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		setActiveRole('AUSRICHTER');
	});
	afterEach(() => {
		setActiveRole(null);
		setRoleInvalidHandler(null);
	});

	it('wiederholt den Request einmal mit der neuen Rolle', async () => {
		setRoleInvalidHandler(async () => {
			setActiveRole('SPORTLEITER');
			return true;
		});
		mockFetch.mockResolvedValueOnce(res(403)).mockResolvedValueOnce(res(200, { ok: true }));
		await expect(apiClient.get('/data', 'tok')).resolves.toEqual({ ok: true });
		expect(headersOf(1)['X-Active-Role']).toBe('SPORTLEITER');
	});

	it('wiederholt nicht endlos, wenn auch der zweite Versuch 403 liefert', async () => {
		const handler = vi.fn().mockResolvedValue(true);
		setRoleInvalidHandler(handler);
		mockFetch.mockResolvedValue(res(403));
		await expect(apiClient.get('/data', 'tok')).rejects.toMatchObject({ status: 403 });
		expect(mockFetch).toHaveBeenCalledTimes(2);
		expect(handler).toHaveBeenCalledTimes(1);
	});

	it('wiederholt nicht bei normalem 403 (Handler meldet false)', async () => {
		setRoleInvalidHandler(async () => false);
		mockFetch.mockResolvedValue(res(403));
		await expect(apiClient.get('/data', 'tok')).rejects.toMatchObject({ status: 403 });
		expect(mockFetch).toHaveBeenCalledTimes(1);
	});

	it('ruft den Handler nicht für /auth/-Endpoints auf', async () => {
		const handler = vi.fn().mockResolvedValue(true);
		setRoleInvalidHandler(handler);
		mockFetch.mockResolvedValue(res(403));
		await expect(apiClient.get('/auth/me', 'tok')).rejects.toMatchObject({ status: 403 });
		expect(handler).not.toHaveBeenCalled();
	});

	it('teilt sich bei parallelen 403 einen Handler-Aufruf', async () => {
		const handler = vi.fn().mockImplementation(async () => {
			setActiveRole('SPORTLEITER');
			return true;
		});
		setRoleInvalidHandler(handler);
		mockFetch.mockImplementation(async (_u: string, init: RequestInit) =>
			(init.headers as Record<string, string>)['X-Active-Role'] === 'AUSRICHTER'
				? res(403)
				: res(200, { ok: true })
		);
		await Promise.all([apiClient.get('/a', 'tok'), apiClient.get('/b', 'tok')]);
		expect(handler).toHaveBeenCalledTimes(1);
	});
});
