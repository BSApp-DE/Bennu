import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

// Issue #112 — aktive Rolle im Auth-Store.
vi.mock('$lib/api/auth', () => ({
	authApi: {
		cookieRefresh: vi.fn(),
		me: vi.fn(),
		login: vi.fn(),
		mfaVerify: vi.fn(),
		mfaResend: vi.fn(),
		register: vi.fn(),
		cookieLogout: vi.fn(),
		getRollen: vi.fn(),
		setAktiveRolle: vi.fn()
	}
}));

import { auth } from '$lib/stores/auth.svelte';
import { authApi } from '$lib/api/auth';
import {
	apiClient,
	setActiveRole,
	clearTokenRefresher,
	setRoleInvalidHandler
} from '$lib/api/client';
import { APIError } from '$lib/api/client';

const mockFetch = vi.fn();
global.fetch = mockFetch;

const me = authApi.me as ReturnType<typeof vi.fn>;
const getRollen = authApi.getRollen as ReturnType<typeof vi.fn>;

const basis = {
	id: 1,
	username: 'u',
	email: 'u@x.de',
	groups: ['Sportleiter', 'Ausrichter'],
	permissions: ['a.sport', 'a.ausricht'],
	is_staff: false,
	rollen: ['SPORTLEITER', 'AUSRICHTER'],
	letzte_rolle: 'SPORTLEITER'
};
const alsSportleiter = { ...basis, groups: ['Sportleiter'], permissions: ['a.sport'] };

function res(status: number, body: unknown = {}) {
	return { ok: status < 400, status, json: vi.fn().mockResolvedValue(body) };
}

describe('AuthStore — aktive Rolle', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		auth.accessToken = null;
		auth.user = null;
		auth.initialized = false;
		auth.activeRole = null;
		setActiveRole(null);
		(authApi.cookieRefresh as ReturnType<typeof vi.fn>).mockResolvedValue({ access: 'tok' });
		(authApi.cookieLogout as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
		mockFetch.mockResolvedValue(res(200, {}));
	});
	afterEach(() => {
		clearTokenRefresher();
		setRoleInvalidHandler(null);
	});

	it('init setzt activeRole aus letzte_rolle und lädt /auth/me erneut (mit Header)', async () => {
		me.mockResolvedValueOnce(basis).mockResolvedValueOnce(alsSportleiter);
		await auth.init();
		expect(auth.activeRole).toBe('SPORTLEITER');
		expect(me).toHaveBeenCalledTimes(2);
		expect(auth.user?.permissions).toEqual(['a.sport']);
		expect(auth.hasPermission('a.ausricht')).toBe(false);
		expect(auth.hasGroup('Ausrichter')).toBe(false);
	});

	it('der erste /auth/me-Aufruf läuft ohne, der zweite mit gesetzter Rolle', async () => {
		const rollenBeiAufruf: (string | null)[] = [];
		me.mockImplementation(async () => {
			await apiClient.get('/auth/me', 'tok'); // spiegelt, ob der Header gerade gesendet würde
			rollenBeiAufruf.push(
				(mockFetch.mock.calls.at(-1)![1].headers as Record<string, string>)['X-Active-Role'] ?? null
			);
			return basis;
		});
		await auth.init();
		expect(rollenBeiAufruf).toEqual([null, 'SPORTLEITER']);
	});

	it('ohne letzte_rolle bleibt activeRole null und /auth/me wird nur einmal geladen', async () => {
		me.mockResolvedValue({ ...basis, letzte_rolle: null, rollen: [] });
		await auth.init();
		expect(auth.activeRole).toBeNull();
		expect(me).toHaveBeenCalledTimes(1);
	});

	it('sendet X-Active-Role bei authentifizierten und nicht bei öffentlichen Aufrufen', async () => {
		me.mockResolvedValue(basis);
		await auth.init();
		mockFetch.mockClear();
		await apiClient.get('/ligen', auth.accessToken);
		await apiClient.get('/public/tabelle');
		expect(mockFetch.mock.calls[0][1].headers['X-Active-Role']).toBe('SPORTLEITER');
		expect(mockFetch.mock.calls[1][1].headers['X-Active-Role']).toBeUndefined();
	});

	it('login lädt die aktive Rolle ebenfalls', async () => {
		(authApi.login as ReturnType<typeof vi.fn>).mockResolvedValue({ access: 'tok' });
		me.mockResolvedValue(basis);
		await auth.login('u', 'pw');
		expect(auth.activeRole).toBe('SPORTLEITER');
	});

	it('completeMfa lädt die aktive Rolle ebenfalls', async () => {
		(authApi.mfaVerify as ReturnType<typeof vi.fn>).mockResolvedValue({ access: 'tok' });
		me.mockResolvedValue(basis);
		await auth.completeMfa('mt', '123456');
		expect(auth.activeRole).toBe('SPORTLEITER');
	});

	it('logout setzt activeRole zurück und stoppt den Header', async () => {
		me.mockResolvedValue(basis);
		await auth.init();
		auth.logout();
		expect(auth.activeRole).toBeNull();
		mockFetch.mockClear();
		await apiClient.get('/x', 'tok');
		expect(mockFetch.mock.calls[0][1].headers['X-Active-Role']).toBeUndefined();
	});

	describe('switchRole', () => {
		const assign = vi.fn();
		const original = window.location;
		beforeEach(() => {
			assign.mockClear();
			Object.defineProperty(window, 'location', { value: { assign }, writable: true });
		});
		afterEach(() => {
			Object.defineProperty(window, 'location', { value: original, writable: true });
		});

		it('speichert die Rolle per API und lädt die ganze Seite neu', async () => {
			auth.accessToken = 'tok';
			(authApi.setAktiveRolle as ReturnType<typeof vi.fn>).mockResolvedValue({});
			await auth.switchRole('AUSRICHTER');
			expect(authApi.setAktiveRolle).toHaveBeenCalledWith('tok', 'AUSRICHTER');
			expect(assign).toHaveBeenCalledWith('/');
		});

		it('lädt nicht neu, wenn das Speichern fehlschlägt', async () => {
			auth.accessToken = 'tok';
			(authApi.setAktiveRolle as ReturnType<typeof vi.fn>).mockRejectedValue(new APIError(403, {}));
			await expect(auth.switchRole('ADMIN')).rejects.toBeInstanceOf(APIError);
			expect(assign).not.toHaveBeenCalled();
		});

		it('tut ohne Token nichts', async () => {
			await auth.switchRole('ADMIN');
			expect(authApi.setAktiveRolle).not.toHaveBeenCalled();
		});
	});

	describe('ungültige Rolle (403)', () => {
		beforeEach(async () => {
			me.mockResolvedValueOnce({ ...basis, letzte_rolle: 'AUSRICHTER' }).mockResolvedValueOnce({
				...basis,
				groups: ['Ausrichter'],
				permissions: ['a.ausricht']
			});
			await auth.init();
			expect(auth.activeRole).toBe('AUSRICHTER');
			vi.clearAllMocks();
		});

		it('fällt auf die letzte_rolle des Servers zurück und wiederholt den Request', async () => {
			mockFetch.mockResolvedValueOnce(res(403)).mockResolvedValueOnce(res(200, { ok: true }));
			getRollen.mockResolvedValue({
				rollen: [{ key: 'SPORTLEITER', label: 'Sportleiter' }],
				letzte_rolle: 'SPORTLEITER'
			});
			me.mockResolvedValue(alsSportleiter);

			await expect(apiClient.get('/data', auth.accessToken)).resolves.toEqual({ ok: true });

			expect(auth.activeRole).toBe('SPORTLEITER');
			expect(auth.user?.permissions).toEqual(['a.sport']);
			expect(mockFetch.mock.calls[1][1].headers['X-Active-Role']).toBe('SPORTLEITER');
		});

		it('endet ohne Schleife, wenn auch der Retry 403 liefert', async () => {
			mockFetch.mockResolvedValue(res(403));
			getRollen.mockResolvedValue({
				rollen: [{ key: 'SPORTLEITER', label: 'x' }],
				letzte_rolle: 'SPORTLEITER'
			});
			me.mockResolvedValue(alsSportleiter);
			await expect(apiClient.get('/data', auth.accessToken)).rejects.toMatchObject({ status: 403 });
			expect(mockFetch).toHaveBeenCalledTimes(2);
			expect(getRollen).toHaveBeenCalledTimes(1);
		});

		it('behält die Rolle bei einem normalen 403 (Rolle ist weiterhin gültig)', async () => {
			mockFetch.mockResolvedValue(res(403));
			getRollen.mockResolvedValue({
				rollen: [{ key: 'AUSRICHTER', label: 'Ausrichter' }],
				letzte_rolle: 'AUSRICHTER'
			});
			await expect(apiClient.get('/data', auth.accessToken)).rejects.toMatchObject({ status: 403 });
			expect(auth.activeRole).toBe('AUSRICHTER');
			expect(mockFetch).toHaveBeenCalledTimes(1);
		});
	});

	it('Rolle zwischen den beiden /auth/me-Aufrufen entzogen → Fallback auf Server-Rolle', async () => {
		me.mockResolvedValueOnce(basis)
			.mockRejectedValueOnce(new APIError(403, {}))
			.mockResolvedValueOnce({ ...alsSportleiter, letzte_rolle: 'AUSRICHTER' });
		getRollen.mockResolvedValue({
			rollen: [{ key: 'AUSRICHTER', label: 'Ausrichter' }],
			letzte_rolle: 'AUSRICHTER'
		});
		await auth.init();
		expect(auth.activeRole).toBe('AUSRICHTER');
		expect(auth.user).not.toBeNull();
	});
});
