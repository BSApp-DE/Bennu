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

// Issue #112 — aktive Rolle: wird an jeden authentifizierten Request (mit Token) gehängt.
// Login/MFA/Refresh/öffentliche Aufrufe übergeben keinen Token und senden den Header nie.
// `/auth/rollen` und `/auth/aktive-rolle` bewusst ohne Header, damit eine ungültige Rolle
// den User nie aussperrt (das Backend wertet den Header dort ohnehin nicht aus).
export const ACTIVE_ROLE_HEADER = 'X-Active-Role';
const NO_ROLE_HEADER = ['/auth/rollen', '/auth/aktive-rolle'];

let _activeRole: string | null = null;

export function setActiveRole(role: string | null) {
	_activeRole = role;
}

// Wird bei einem 403 aufgerufen, obwohl der Header gesendet wurde: liefert true, wenn die
// aktive Rolle ungültig war und ersetzt wurde (Request wird dann genau einmal wiederholt).
type RoleInvalidHandler = () => Promise<boolean>;
let _roleInvalidHandler: RoleInvalidHandler | null = null;
let _roleInvalidPromise: Promise<boolean> | null = null;

export function setRoleInvalidHandler(fn: RoleInvalidHandler | null) {
	_roleInvalidHandler = fn;
	_roleInvalidPromise = null;
}

function roleHeader(endpoint: string, token?: string | null): Record<string, string> {
	if (!token || !_activeRole || NO_ROLE_HEADER.some((p) => endpoint.startsWith(p))) return {};
	return { [ACTIVE_ROLE_HEADER]: _activeRole };
}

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
	if (!shouldRefresh) return retryOnInvalidRole(endpoint, init, res, withToken);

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

/**
 * 403 trotz gesendetem `X-Active-Role` kann bedeuten, dass die Rolle inzwischen entzogen wurde.
 * Der Handler prüft das und setzt die Rolle zurück; dann wird der Request einmal wiederholt
 * (mit dem dann aktuellen Header). Kein weiterer Retry → keine Schleife.
 */
async function retryOnInvalidRole(
	endpoint: string,
	init: RequestInit,
	res: Response,
	withToken: (token: string) => Record<string, string>
): Promise<Response> {
	const headers = (init.headers ?? {}) as Record<string, string>;
	const auth = headers['Authorization'];
	if (
		res.status !== 403 ||
		!_roleInvalidHandler ||
		!headers[ACTIVE_ROLE_HEADER] ||
		!auth?.startsWith('Bearer ') ||
		endpoint.startsWith('/auth/')
	) {
		return res;
	}
	if (!_roleInvalidPromise) {
		_roleInvalidPromise = _roleInvalidHandler().finally(() => {
			_roleInvalidPromise = null;
		});
	}
	const changed = await _roleInvalidPromise;
	if (!changed) return res;
	return fetchOnce(endpoint, { ...init, headers: withToken(auth.slice('Bearer '.length)) });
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
	Object.assign(headers, roleHeader(endpoint, token), options.headers ?? {});

	const res = await fetchWithRefresh(
		endpoint,
		{ credentials: 'include', ...options, headers },
		// options.headers must come first so Authorization with the fresh token wins.
		(newToken) => ({
			'Content-Type': 'application/json',
			...roleHeader(endpoint, newToken),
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
	const headers: Record<string, string> = { ...roleHeader(endpoint, token) };
	if (token) headers['Authorization'] = `Bearer ${token}`;
	const res = await fetchWithRefresh(
		endpoint,
		{ method: 'PATCH', body: formData, headers },
		(newToken) => ({ ...roleHeader(endpoint, newToken), Authorization: `Bearer ${newToken}` })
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

	put: <T>(endpoint: string, body: unknown, token?: string | null) =>
		request<T>(endpoint, { method: 'PUT', body: JSON.stringify(body) }, token),

	delete: <T>(endpoint: string, token?: string | null, body?: unknown) =>
		request<T>(
			endpoint,
			{ method: 'DELETE', ...(body !== undefined ? { body: JSON.stringify(body) } : {}) },
			token
		),

	uploadFile: <T>(endpoint: string, formData: FormData, token?: string | null) =>
		uploadFile<T>(endpoint, formData, token)
};
