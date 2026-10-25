import { describe, it, expect, vi, beforeEach } from 'vitest';
import { APIError, apiClient, setTokenRefresher, clearTokenRefresher } from '$lib/api/client';

// Issue #127 — uploadFile braucht dieselbe 401 → Refresh → Retry-Logik wie request().
const mockFetch = vi.fn();
global.fetch = mockFetch;

function res(status: number, body: unknown = {}) {
	return { ok: status < 400, status, json: vi.fn().mockResolvedValue(body) };
}

describe('apiClient.uploadFile — auto token refresh on 401', () => {
	const form = new FormData();

	beforeEach(() => {
		vi.clearAllMocks();
		mockFetch.mockReset();
		clearTokenRefresher();
	});

	it('wiederholt den Upload mit neuem Token nach erfolgreichem Refresh', async () => {
		mockFetch
			.mockResolvedValueOnce(res(401, { detail: 'Invalid token' }))
			.mockResolvedValueOnce(res(200, { logo: 'x.png' }));
		const refresher = vi.fn().mockResolvedValue('new-token');
		setTokenRefresher(refresher);

		const result = await apiClient.uploadFile('/ligen/1/logo', form, 'old-token');

		expect(result).toEqual({ logo: 'x.png' });
		expect(refresher).toHaveBeenCalledTimes(1);
		expect(mockFetch).toHaveBeenCalledTimes(2);
		const [, first] = mockFetch.mock.calls[0];
		const [, retry] = mockFetch.mock.calls[1];
		expect(first.headers['Authorization']).toBe('Bearer old-token');
		expect(retry.headers['Authorization']).toBe('Bearer new-token');
		expect(retry.body).toBe(form);
		expect(retry.headers['Content-Type']).toBeUndefined();
	});

	it('wirft APIError ohne Retry, wenn der Refresh fehlschlägt (kein Loop)', async () => {
		mockFetch.mockResolvedValue(res(401, { detail: 'Invalid token' }));
		setTokenRefresher(vi.fn().mockResolvedValue(null));

		await expect(apiClient.uploadFile('/ligen/1/logo', form, 'old')).rejects.toThrow(APIError);
		expect(mockFetch).toHaveBeenCalledTimes(1);
	});

	it('wirft APIError, wenn auch der Retry 401 liefert — genau ein Retry', async () => {
		mockFetch.mockResolvedValue(res(401, { detail: 'Invalid token' }));
		setTokenRefresher(vi.fn().mockResolvedValue('new-token'));

		await expect(apiClient.uploadFile('/ligen/1/logo', form, 'old')).rejects.toMatchObject({
			status: 401
		});
		expect(mockFetch).toHaveBeenCalledTimes(2);
	});

	it('lässt Nicht-401-Fehler unverändert durch', async () => {
		mockFetch.mockResolvedValue(res(413, { detail: 'zu groß' }));
		const refresher = vi.fn();
		setTokenRefresher(refresher);

		await expect(apiClient.uploadFile('/ligen/1/logo', form, 'old')).rejects.toMatchObject({
			status: 413
		});
		expect(refresher).not.toHaveBeenCalled();
	});

	it('parallele 401s (Upload + Request) lösen nur einen Refresh aus', async () => {
		mockFetch
			.mockResolvedValueOnce(res(401))
			.mockResolvedValueOnce(res(401))
			.mockResolvedValueOnce(res(200, { a: 1 }))
			.mockResolvedValueOnce(res(200, { b: 2 }));
		const refresher = vi.fn().mockResolvedValue('new-token');
		setTokenRefresher(refresher);

		const [a, b] = await Promise.all([
			apiClient.uploadFile('/ligen/1/logo', form, 'old'),
			apiClient.get('/data', 'old')
		]);

		expect(refresher).toHaveBeenCalledTimes(1);
		expect([a, b]).toEqual([{ a: 1 }, { b: 2 }]);
	});
});
