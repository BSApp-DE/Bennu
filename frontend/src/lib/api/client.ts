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

async function request<T>(
	endpoint: string,
	options: RequestInit = {},
	token?: string | null
): Promise<T> {
	const headers: Record<string, string> = { 'Content-Type': 'application/json' };
	if (token) headers['Authorization'] = `Bearer ${token}`;
	Object.assign(headers, options.headers ?? {});

	const res = await fetch(`${API_URL}${endpoint}`, { credentials: 'include', ...options, headers });

	if (!res.ok) {
		const shouldRefresh =
			res.status === 401 &&
			_tokenRefresher !== null &&
			!NO_AUTO_REFRESH.some((prefix) => endpoint.startsWith(prefix));

		if (shouldRefresh) {
			// Deduplicate: concurrent 401s share one refresh call.
			if (!_refreshPromise) {
				_refreshPromise = _tokenRefresher!().finally(() => {
					_refreshPromise = null;
				});
			}
			const newToken = await _refreshPromise;
			if (newToken) {
				// options.headers must come first so Authorization with the fresh token wins.
				const retryHeaders: Record<string, string> = {
					'Content-Type': 'application/json',
					...((options.headers as Record<string, string>) ?? {}),
					Authorization: `Bearer ${newToken}`
				};
				const retryRes = await fetch(`${API_URL}${endpoint}`, {
					credentials: 'include',
					...options,
					headers: retryHeaders
				});
				if (!retryRes.ok) {
					const data = await retryRes.json().catch(() => ({}));
					throw new APIError(retryRes.status, data);
				}
				if (retryRes.status === 204) return undefined as T;
				return retryRes.json();
			}
		}

		const data = await res.json().catch(() => ({}));
		throw new APIError(res.status, data);
	}
	if (res.status === 204) return undefined as T;
	return res.json();
}

async function uploadFile<T>(
	endpoint: string,
	formData: FormData,
	token?: string | null
): Promise<T> {
	const headers: Record<string, string> = {};
	if (token) headers['Authorization'] = `Bearer ${token}`;
	const res = await fetch(`${API_URL}${endpoint}`, { method: 'PATCH', body: formData, headers });
	if (!res.ok) {
		const data = await res.json().catch(() => ({}));
		throw new APIError(res.status, data);
	}
	if (res.status === 204) return undefined as T;
	return res.json();
}

async function downloadBlob(endpoint: string, filename: string, token?: string | null): Promise<void> {
	const headers: Record<string, string> = {};
	if (token) headers['Authorization'] = `Bearer ${token}`;
	const res = await fetch(`${API_URL}${endpoint}`, { method: 'GET', headers });
	if (!res.ok) {
		const data = await res.json().catch(() => ({}));
		throw new APIError(res.status, data);
	}
	const blob = await res.blob();
	const url = URL.createObjectURL(blob);
	const a = document.createElement('a');
	a.href = url;
	a.download = filename;
	a.click();
	URL.revokeObjectURL(url);
}

export const apiClient = {
	get: <T>(endpoint: string, token?: string | null) =>
		request<T>(endpoint, { method: 'GET' }, token),

	post: <T>(endpoint: string, body: unknown, token?: string | null) =>
		request<T>(endpoint, { method: 'POST', body: JSON.stringify(body) }, token),

	patch: <T>(endpoint: string, body: unknown, token?: string | null) =>
		request<T>(endpoint, { method: 'PATCH', body: JSON.stringify(body) }, token),

	delete: <T>(endpoint: string, token?: string | null) =>
		request<T>(endpoint, { method: 'DELETE' }, token),

	uploadFile: <T>(endpoint: string, formData: FormData, token?: string | null) =>
		uploadFile<T>(endpoint, formData, token),

	downloadBlob
};
