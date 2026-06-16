import { describe, it, expect, vi, beforeEach } from 'vitest';
import { APIError, apiClient, setTokenRefresher, clearTokenRefresher } from '$lib/api/client';

const mockFetch = vi.fn();
global.fetch = mockFetch;

function makeResponse(status: number, body: unknown, ok = status < 400) {
	return {
		ok,
		status,
		json: vi.fn().mockResolvedValue(body),
		blob: vi.fn().mockResolvedValue(new Blob())
	};
}

describe('apiClient — auto token refresh on 401', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		clearTokenRefresher();
	});

	it('retries with new token after successful refresh', async () => {
		// First call returns 401, retry returns 200
		mockFetch
			.mockResolvedValueOnce(makeResponse(401, { detail: 'expired' }, false))
			.mockResolvedValueOnce(makeResponse(200, { id: 1 }));

		setTokenRefresher(vi.fn().mockResolvedValue('new-token'));

		const result = await apiClient.get('/data', 'old-token');
		expect(result).toEqual({ id: 1 });

		// Second fetch must use the new token
		const [, retryOptions] = mockFetch.mock.calls[1];
		expect(retryOptions.headers['Authorization']).toBe('Bearer new-token');
	});

	it('throws APIError when refresh returns null (cookie expired)', async () => {
		mockFetch.mockResolvedValue(makeResponse(401, { detail: 'expired' }, false));

		setTokenRefresher(vi.fn().mockResolvedValue(null));

		await expect(apiClient.get('/data', 'old-token')).rejects.toThrow(APIError);
		// Only one fetch attempt — no retry without a new token
		expect(mockFetch).toHaveBeenCalledTimes(1);
	});

	it('throws APIError without retry when no refresher is registered', async () => {
		mockFetch.mockResolvedValue(makeResponse(401, {}, false));

		await expect(apiClient.get('/data', 'token')).rejects.toMatchObject({ status: 401 });
		expect(mockFetch).toHaveBeenCalledTimes(1);
	});

	it('does not retry auth endpoints to avoid infinite loops', async () => {
		mockFetch.mockResolvedValue(makeResponse(401, {}, false));

		const refresher = vi.fn().mockResolvedValue('new-token');
		setTokenRefresher(refresher);

		await expect(apiClient.post('/auth/token-refresh', {})).rejects.toMatchObject({ status: 401 });
		expect(refresher).not.toHaveBeenCalled();
		expect(mockFetch).toHaveBeenCalledTimes(1);
	});

	it('does not retry /auth/login on 401', async () => {
		mockFetch.mockResolvedValue(makeResponse(401, {}, false));

		const refresher = vi.fn().mockResolvedValue('new-token');
		setTokenRefresher(refresher);

		await expect(apiClient.post('/auth/login', {})).rejects.toMatchObject({ status: 401 });
		expect(refresher).not.toHaveBeenCalled();
	});

	it('does not retry /auth/mfa/ endpoints on 401', async () => {
		mockFetch.mockResolvedValue(makeResponse(401, {}, false));

		const refresher = vi.fn().mockResolvedValue('new-token');
		setTokenRefresher(refresher);

		await expect(apiClient.post('/auth/mfa/verify', {})).rejects.toMatchObject({ status: 401 });
		expect(refresher).not.toHaveBeenCalled();
	});

	it('deduplicates concurrent 401s — refresher called only once', async () => {
		// All three initial calls return 401; retries return 200
		mockFetch
			.mockResolvedValueOnce(makeResponse(401, {}, false))
			.mockResolvedValueOnce(makeResponse(401, {}, false))
			.mockResolvedValueOnce(makeResponse(401, {}, false))
			.mockResolvedValue(makeResponse(200, { ok: true }));

		const refresher = vi.fn().mockResolvedValue('new-token');
		setTokenRefresher(refresher);

		await Promise.all([
			apiClient.get('/a', 'old'),
			apiClient.get('/b', 'old'),
			apiClient.get('/c', 'old')
		]);

		expect(refresher).toHaveBeenCalledTimes(1);
	});

	it('throws APIError when retry also returns 401', async () => {
		mockFetch
			.mockResolvedValueOnce(makeResponse(401, { detail: 'expired' }, false))
			.mockResolvedValueOnce(makeResponse(401, { detail: 'still expired' }, false));

		setTokenRefresher(vi.fn().mockResolvedValue('new-token'));

		const err = await apiClient.get('/data', 'token').catch((e) => e);
		expect(err).toBeInstanceOf(APIError);
		expect((err as APIError).status).toBe(401);
	});
});
