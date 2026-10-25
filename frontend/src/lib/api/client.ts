import { API_URL } from '$lib/config';

export class APIError extends Error {
	constructor(
		public readonly status: number,
		public readonly data: unknown
	) {
		super(`API Error ${status}`);
	}
}

type TokenRefresher = () => Promise<string | null>;

let _tokenRefresher: TokenRefresher | null = null;
let _refreshPromise: Promise<string | null> | null = null;

// Auth endpoints must never trigger auto-refresh to avoid infinite loops.
const NO_AUTO_REFRESH = ['/auth/token-refresh', '/auth/login', '/auth/mfa/'];

export function setTokenRefresher(fn: TokenRefresher) {
	_tokenRefresher = fn;
}

export function clearTokenRefresher() {
	_tokenRefresher = null;
	_refreshPromise = null;
}

async function fetchOnce(endpoint: string, init: RequestInit): Promise<Response> {
	try {
		return await fetch(`${API_URL}${endpoint}`, init);
	} catch (err) {
		throw new APIError(0, { detail: (err as Error).message || 'Netzwerkfehler' });
	}
}

/**
 * Führt den Request aus; bei 401 (und registriertem Refresher) wird der Token genau einmal
 * erneuert und der Request mit dem frischen Token wiederholt. Parallele 401s teilen sich
 * einen Refresh-Call. `withToken` baut die Header für den Retry mit dem neuen Token.
 */
async function fetchWithRefresh(
	endpoint: string,
	init: RequestInit,
	withToken: (token: string) => Record<string, string>
): Promise<Response> {
	const res = await fetchOnce(endpoint, init);
	const shouldRefresh =
		res.status === 401 &&
		_tokenRefresher !== null &&
		!NO_AUTO_REFRESH.some((prefix) => endpoint.startsWith(prefix));
	if (!shouldRefresh) return res;

	// Deduplicate: concurrent 401s share one refresh call.
	if (!_refreshPromise) {
		_refreshPromise = _tokenRefresher!().finally(() => {
			_refreshPromise = null;
		});
	}
	const newToken = await _refreshPromise;
	if (!newToken) return res;
	return fetchOnce(endpoint, { ...init, headers: withToken(newToken) });
}

async function parseResponse<T>(res: Response): Promise<T> {
	if (!res.ok) {
		const data = await res.json().catch(() => ({}));
		throw new APIError(res.status, data);
	}
	if (res.status === 204) return undefined as T;
	return res.json();
}

async function request<T>(
	endpoint: string,
	options: RequestInit = {},
	token?: string | null
): Promise<T> {
	const headers: Record<string, string> = { 'Content-Type': 'application/json' };
	if (token) headers['Authorization'] = `Bearer ${token}`;
	Object.assign(headers, options.headers ?? {});

	const res = await fetchWithRefresh(
		endpoint,
		{ credentials: 'include', ...options, headers },
		// options.headers must come first so Authorization with the fresh token wins.
		(newToken) => ({
			'Content-Type': 'application/json',
			...((options.headers as Record<string, string>) ?? {}),
			Authorization: `Bearer ${newToken}`
		})
	);
	return parseResponse<T>(res);
}

async function uploadFile<T>(
	endpoint: string,
	formData: FormData,
	token?: string | null
): Promise<T> {
	// Kein Content-Type setzen — der Browser ergänzt die Multipart-Boundary selbst.
	const headers: Record<string, string> = {};
	if (token) headers['Authorization'] = `Bearer ${token}`;
	const res = await fetchWithRefresh(
		endpoint,
		{ method: 'PATCH', body: formData, headers },
		(newToken) => ({ Authorization: `Bearer ${newToken}` })
	);
	return parseResponse<T>(res);
}

export const apiClient = {
	get: <T>(endpoint: string, token?: string | null) =>
		request<T>(endpoint, { method: 'GET' }, token),

	post: <T>(endpoint: string, body: unknown, token?: string | null) =>
		request<T>(endpoint, { method: 'POST', body: JSON.stringify(body) }, token),

	patch: <T>(endpoint: string, body: unknown, token?: string | null) =>
		request<T>(endpoint, { method: 'PATCH', body: JSON.stringify(body) }, token),

	delete: <T>(endpoint: string, token?: string | null, body?: unknown) =>
		request<T>(
			endpoint,
			{ method: 'DELETE', ...(body !== undefined ? { body: JSON.stringify(body) } : {}) },
			token
		),

	uploadFile: <T>(endpoint: string, formData: FormData, token?: string | null) =>
		uploadFile<T>(endpoint, formData, token)
};
