import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { APIError, apiClient } from '$lib/api/client';

const mockFetch = vi.fn();
global.fetch = mockFetch;

function makeResponse(status: number, body: unknown, ok = status < 400) {
	return {
		ok,
		status,
		json: vi.fn().mockResolvedValue(body),
		blob: vi.fn().mockResolvedValue(new Blob()),
		text: vi.fn().mockResolvedValue(String(body))
	};
}

describe('APIError', () => {
	it('stores status and data', () => {
		const err = new APIError(404, { detail: 'Not found' });
		expect(err.status).toBe(404);
		expect(err.data).toEqual({ detail: 'Not found' });
		expect(err).toBeInstanceOf(Error);
	});
});

describe('apiClient.get', () => {
	beforeEach(() => vi.clearAllMocks());

	it('makes a GET request and returns JSON', async () => {
		mockFetch.mockResolvedValue(makeResponse(200, { id: 1 }));
		const result = await apiClient.get('/test');
		expect(mockFetch).toHaveBeenCalledWith(
			expect.stringContaining('/test'),
			expect.objectContaining({ method: 'GET' })
		);
		expect(result).toEqual({ id: 1 });
	});

	it('passes Bearer token in Authorization header', async () => {
		mockFetch.mockResolvedValue(makeResponse(200, {}));
		await apiClient.get('/secure', 'my-token');
		const [, options] = mockFetch.mock.calls[0];
		expect(options.headers['Authorization']).toBe('Bearer my-token');
	});

	it('throws APIError on 4xx response', async () => {
		mockFetch.mockResolvedValue(makeResponse(404, { detail: 'Not found' }, false));
		await expect(apiClient.get('/missing')).rejects.toThrow(APIError);
	});

	it('throws APIError with correct status', async () => {
		mockFetch.mockResolvedValue(makeResponse(403, {}, false));
		const err = await apiClient.get('/forbidden').catch((e) => e);
		expect(err).toBeInstanceOf(APIError);
		expect((err as APIError).status).toBe(403);
	});
});

describe('apiClient.post', () => {
	beforeEach(() => vi.clearAllMocks());

	it('sends JSON body', async () => {
		mockFetch.mockResolvedValue(makeResponse(201, { id: 2 }));
		await apiClient.post('/items', { name: 'Test' });
		const [, options] = mockFetch.mock.calls[0];
		expect(options.method).toBe('POST');
		expect(JSON.parse(options.body)).toEqual({ name: 'Test' });
	});
});

describe('apiClient.patch', () => {
	beforeEach(() => vi.clearAllMocks());

	it('sends PATCH with body', async () => {
		mockFetch.mockResolvedValue(makeResponse(200, { updated: true }));
		await apiClient.patch('/items/1', { name: 'Updated' });
		const [, options] = mockFetch.mock.calls[0];
		expect(options.method).toBe('PATCH');
	});
});

describe('apiClient.delete', () => {
	beforeEach(() => vi.clearAllMocks());

	it('returns undefined on 204', async () => {
		mockFetch.mockResolvedValue({ ok: true, status: 204, json: vi.fn() });
		const result = await apiClient.delete('/items/1');
		expect(result).toBeUndefined();
	});
});
