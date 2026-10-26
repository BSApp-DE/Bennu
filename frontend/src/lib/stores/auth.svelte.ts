import { goto } from '$app/navigation';
import { authApi, type RegisterCaptcha, type RolleKey, type User } from '$lib/api/auth';
import {
	setTokenRefresher,
	clearTokenRefresher,
	setActiveRole,
	setRoleInvalidHandler,
	APIError
} from '$lib/api/client';

// Issue #16 — Multi-Tab-Race beim rotierenden Refresh-Token: NINJA_JWT rotiert bei jedem
// Refresh den Cookie und blacklisted den alten (backend/backend/settings.py, bewusst so
// belassen — Schutz gegen Token-Replay). Der Cookie ist browser-/origin-weit, nicht pro Tab.
// Ohne Koordination können zwei Tabs, die fast gleichzeitig refreshen, sich gegenseitig
// aussperren: der zweite Request ist mit dem inzwischen vom ersten Tab bereits rotierten
// (jetzt blacklisted) Token unterwegs → 401, Tab erscheint fälschlich ausgeloggt.
//
// Fix rein clientseitig (Backend-Rotation/Blacklist bleibt unangetastet):
// - `navigator.locks` serialisiert den eigentlichen Refresh-Call tab-übergreifend, sodass
//   zu jedem Zeitpunkt nur ein Tab tatsächlich den Cookie rotiert.
// - `BroadcastChannel` verteilt den frischen Access-Token an wartende Geschwister-Tabs,
//   die dann selbst keinen weiteren (redundanten) Refresh-Call mehr auslösen müssen.
//
// Beides mit Feature-Detection: `navigator.locks` existiert nur in Secure Contexts
// (HTTPS oder `localhost`) — im e2e-Docker-Stack läuft die App unter dem Hostnamen `app.e2e`
// (kein Secure Context, siehe docker-compose.test.yml), dort greift automatisch der Fallback
// (heutiges Verhalten, kein Rückschritt). In Produktion (HTTPS) wirkt der Fix vollständig.
// `navigator.locks` kann in manchen Umgebungen (z.B. happy-dom in Vitest) als Property
// existieren, aber `null` sein — daher Truthy-Check statt `'locks' in navigator`.
const _authChannel =
	typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('auth-sync') : null;

class AuthStore {
	accessToken = $state<string | null>(null);
	user = $state<User | null>(null);
	// Issue #112 — aktive Rolle (kommt als `letzte_rolle` vom Backend); wird als `X-Active-Role`
	// an jeden authentifizierten API-Call gehängt, `user.permissions`/`is_staff` gelten dann nur für sie.
	activeRole = $state<RolleKey | null>(null);
	loading = $state(false);
	initialized = $state(false);

	// Von einem anderen Tab per BroadcastChannel geteilter, frisch rotierter Access-Token —
	// wird beim nächsten eigenen Refresh-Versuch statt eines weiteren Netzwerk-Roundtrips
	// verwendet, falls er noch aktuell genug ist (siehe _recentBroadcastToken()).
	private _sharedToken: string | null = null;
	private _sharedTokenAt = 0;
	private static readonly _SHARED_TOKEN_TTL_MS = 5000;

	constructor() {
		_authChannel?.addEventListener('message', (e: MessageEvent) => {
			if (e.data?.type === 'token' && typeof e.data.access === 'string') {
				this._sharedToken = e.data.access;
				this._sharedTokenAt = Date.now();
			}
		});
	}

	private _recentBroadcastToken(): string | null {
		if (!this._sharedToken || Date.now() - this._sharedTokenAt > AuthStore._SHARED_TOKEN_TTL_MS) {
			return null;
		}
		const token = this._sharedToken;
		this._sharedToken = null;
		return token;
	}

	// Wartet kurz auf die nächste per BroadcastChannel eintreffende Token-Nachricht eines
	// Geschwister-Tabs (statt nur auf einen bereits vorliegenden `_sharedToken` zu prüfen).
	// Genutzt vom Non-Lock-Fallback in `_refreshWithLock()`, wenn der eigene Refresh-Call
	// verliert (401 durch bereits rotierten/blacklisted Token) — der gewinnende Tab
	// broadcastet seinen frischen Token typischerweise innerhalb von Millisekunden.
	private _waitForBroadcastToken(timeoutMs: number): Promise<string | null> {
		if (!_authChannel) return Promise.resolve(null);
		return new Promise((resolve) => {
			const handler = (e: MessageEvent) => {
				if (e.data?.type === 'token' && typeof e.data.access === 'string') {
					clearTimeout(timer);
					_authChannel?.removeEventListener('message', handler);
					resolve(e.data.access);
				}
			};
			const timer = setTimeout(() => {
				_authChannel?.removeEventListener('message', handler);
				resolve(null);
			}, timeoutMs);
			_authChannel.addEventListener('message', handler);
		});
	}

	get isAuthenticated() {
		return this.accessToken !== null;
	}

	hasPermission(permission: string): boolean {
		return this.user?.permissions.includes(permission) ?? false;
	}

	hasGroup(group: string): boolean {
		return this.user?.groups.includes(group) ?? false;
	}

	async init() {
		try {
			// Access-Token lebt nur im Memory — bei jedem Seitenaufruf via Cookie erneuern.
			const ok = await this.tryRefresh();
			if (!ok) {
				this.clear();
			} else {
				this._registerRefresher();
			}
		} finally {
			this.initialized = true;
		}
	}

	// Muss nach jedem erfolgreichen Login (init, login, completeMfa) aktiv sein — sonst
	// bleibt ein 401 nach Ablauf des Access-Tokens ohne stillen Refresh (Issue #127).
	// Idempotent: setTokenRefresher überschreibt nur die Referenz.
	private _registerRefresher() {
		setRoleInvalidHandler(() => this._onInvalidRole());
		setTokenRefresher(async () => {
			const refreshed = await this.tryRefresh();
			if (!refreshed) {
				this.clear();
				goto('/login');
				return null;
			}
			return this.accessToken;
		});
	}

	async tryRefresh(): Promise<boolean> {
		try {
			const access = await this._refreshWithLock();
			this.accessToken = access;
			await this._loadUser(access);
			return true;
		} catch {
			return false;
		}
	}

	// Issue #112 — Henne-Ei: der erste /auth/me-Aufruf läuft ohne Header (liefert die Vereinigung
	// aller Rechte plus `letzte_rolle`); danach wird /auth/me MIT Header geladen, damit
	// `permissions`/`is_staff`/`groups` nur noch die aktive Rolle widerspiegeln.
	private async _loadUser(access: string) {
		this._applyRole(null);
		const basis = await authApi.me(access);
		const rolle = basis.letzte_rolle ?? null;
		if (!rolle) {
			this.user = basis;
			return;
		}
		this._applyRole(rolle);
		try {
			this.user = await authApi.me(access);
		} catch (err) {
			// Rolle zwischen den beiden Aufrufen entzogen (403/422): die vom Server bereinigte
			// `letzte_rolle` übernehmen statt hängen zu bleiben.
			if (!(err instanceof APIError) || (err.status !== 403 && err.status !== 422)) throw err;
			await this._fallbackRole(access);
		}
	}

	private _applyRole(rolle: RolleKey | null) {
		this.activeRole = rolle;
		setActiveRole(rolle);
	}

	// Server-seitig bereinigte letzte Rolle holen (selbstheilend) und /auth/me damit neu laden.
	private async _fallbackRole(access: string, bekannt?: RolleKey | null) {
		const letzte_rolle =
			bekannt !== undefined ? bekannt : (await authApi.getRollen(access)).letzte_rolle;
		this._applyRole(letzte_rolle);
		this.user = await authApi.me(access);
	}

	// Handler für 403 trotz Header (siehe client.ts): war die aktive Rolle tatsächlich ungültig
	// (z.B. inzwischen entzogen), auf `letzte_rolle` des Servers zurückfallen; true = Rolle
	// geändert, der Request darf einmal wiederholt werden. Ein „normales" 403 → false.
	private async _onInvalidRole(): Promise<boolean> {
		const token = this.accessToken;
		if (!token || !this.activeRole) return false;
		try {
			const { rollen, letzte_rolle } = await authApi.getRollen(token);
			if (rollen.some((r) => r.key === this.activeRole)) return false;
			await this._fallbackRole(token, letzte_rolle);
			return true;
		} catch {
			return false;
		}
	}

	/**
	 * Rolle wechseln: serverseitig speichern, dann die ganze Seite neu laden (kein partielles
	 * Daten-Refresh) — nach dem Reload wird `letzte_rolle` automatisch wieder aktiv.
	 */
	async switchRole(rolle: RolleKey) {
		if (!this.accessToken) return;
		await authApi.setAktiveRolle(this.accessToken, rolle);
		window.location.assign('/');
	}

	// Issue #16: der eigentliche Cookie-Refresh läuft — wenn verfügbar — innerhalb eines
	// tab-übergreifenden Locks, damit nicht zwei Tabs gleichzeitig den rotierenden Refresh-
	// Token-Cookie erneuern und sich dabei gegenseitig aussperren (der zweite Request wäre
	// sonst mit dem vom ersten Tab bereits rotierten, jetzt blacklisted Token unterwegs).
	private async _refreshWithLock(): Promise<string> {
		if (typeof navigator === 'undefined' || !navigator.locks) {
			// Kein Secure Context (z.B. e2e-Docker-Stack unter app.e2e ohne HTTPS) oder
			// Browser ohne Web-Locks-Unterstützung — kein serialisierender Lock möglich, der
			// Race aus Issue #16 kann hier weiterhin auftreten (zwei Tabs schicken den Refresh
			// nahezu gleichzeitig, einer verliert mit 401 gegen den bereits rotierten/
			// blacklisted Token). Statt den Verlierer-Tab sofort auszuloggen: kurz auf den
			// Broadcast des Gewinner-Tabs warten (der postet seinen frischen Token binnen
			// Millisekunden) und dessen Token übernehmen.
			try {
				const { access } = await authApi.cookieRefresh();
				_authChannel?.postMessage({ type: 'token', access });
				return access;
			} catch (err) {
				const fromSibling =
					this._recentBroadcastToken() ?? (await this._waitForBroadcastToken(2000));
				if (fromSibling) return fromSibling;
				throw err;
			}
		}
		return navigator.locks.request('auth-token-refresh', async () => {
			// Zwischen dem Warten auf den Lock und dessen Erhalt könnte ein anderer Tab
			// bereits erfolgreich rotiert und das Ergebnis geteilt haben — dann diesen
			// Token wiederverwenden statt ein zweites Mal (unnötig) zu rotieren.
			const shared = this._recentBroadcastToken();
			if (shared) return shared;
			const { access } = await authApi.cookieRefresh();
			_authChannel?.postMessage({ type: 'token', access });
			return access;
		});
	}

	/**
	 * Gibt bei Erfolg null zurück, bei MFA-Anforderung { mfa_token, method }.
	 */
	async login(
		username: string,
		password: string
	): Promise<{ mfa_token: string; method: string } | null> {
		this.loading = true;
		try {
			const result = await authApi.login(username, password);
			if (result.mfa_required && result.mfa_token && result.method) {
				return { mfa_token: result.mfa_token, method: result.method };
			}
			const access = result.access!;
			this.accessToken = access;
			await this._loadUser(access);
			this._registerRefresher();
			return null;
		} finally {
			this.loading = false;
		}
	}

	async completeMfa(mfa_token: string, code: string) {
		this.loading = true;
		try {
			const { access } = await authApi.mfaVerify(mfa_token, code);
			this.accessToken = access;
			await this._loadUser(access);
			this._registerRefresher();
		} finally {
			this.loading = false;
		}
	}

	async register(
		username: string,
		email: string,
		password: string,
		passwordConfirm: string,
		vereinName: string,
		vereinNummer: string,
		regionId: number,
		captcha?: RegisterCaptcha | null,
		website?: string
	) {
		this.loading = true;
		try {
			return await authApi.register(
				username,
				email,
				password,
				passwordConfirm,
				vereinName,
				vereinNummer,
				regionId,
				captcha,
				website
			);
		} finally {
			this.loading = false;
		}
	}

	logout() {
		clearTokenRefresher();
		setRoleInvalidHandler(null);
		authApi.cookieLogout().catch(() => {});
		this.clear();
	}

	private clear() {
		this.accessToken = null;
		this.user = null;
		this._applyRole(null);
	}
}

export const auth = new AuthStore();
