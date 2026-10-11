// Issue #86 — unsichtbares Captcha (Proof-of-Work) für das Registrierungsformular.
// Keine externen Anfragen, keine Cookies; die Aufgabe kommt von GET /api/auth/captcha (Issue #85).
import { authApi, type CaptchaChallenge, type RegisterCaptcha } from '$lib/api/auth';
import { findNonce } from './captchaSolver';

/** Sekunden vor Ablauf, ab denen automatisch eine frische Aufgabe geholt wird. */
const REFRESH_MARGIN_SECONDS = 30;
/**
 * Das Backend lehnt zu schnell eingereichte Lösungen ab (REGISTER_CAPTCHA_MIN_SECONDS, Default 3).
 * Ist die Lösung früher fertig, wartet `solution()` entsprechend, statt abgelehnt zu werden.
 */
const MIN_AGE_MS = 3500;

export class CaptchaUnsupportedError extends Error {
	constructor() {
		super('crypto.subtle is not available');
		this.name = 'CaptchaUnsupportedError';
	}
}

export interface CaptchaController {
	solution(): Promise<RegisterCaptcha | null>;
	refresh(): void;
	dispose(): void;
}

type SolveHandle = { promise: Promise<string>; cancel: () => void };

function solveInWorker(salt: string, difficulty: number): SolveHandle | null {
	if (typeof Worker === 'undefined') return null;
	let worker: Worker;
	try {
		worker = new Worker(new URL('./captcha.worker.ts', import.meta.url), { type: 'module' });
	} catch {
		return null;
	}
	const promise = new Promise<string>((resolve, reject) => {
		worker.onmessage = (e: MessageEvent<{ nonce?: string; error?: string }>) => {
			worker.terminate();
			if (e.data.nonce !== undefined) resolve(e.data.nonce);
			else reject(new Error(e.data.error ?? 'captcha worker failed'));
		};
		worker.onerror = (e) => {
			worker.terminate();
			reject(new Error(e.message || 'captcha worker failed'));
		};
		worker.postMessage({ salt, difficulty });
	});
	return { promise, cancel: () => worker.terminate() };
}

/**
 * Löst eine Aufgabe: `nonce` mit mindestens `difficulty` führenden Null-Bits in SHA-256(salt + nonce).
 * Bevorzugt im Web Worker, sonst in kleinen asynchronen Batches im Hauptthread.
 */
export function solveChallenge(
	challenge: Pick<CaptchaChallenge, 'salt' | 'difficulty'>
): SolveHandle {
	if (typeof crypto === 'undefined' || !crypto.subtle) {
		return { promise: Promise.reject(new CaptchaUnsupportedError()), cancel: () => {} };
	}
	const salt = challenge.salt ?? '';
	const difficulty = challenge.difficulty ?? 0;
	const viaWorker = solveInWorker(salt, difficulty);
	if (viaWorker) return viaWorker;

	let cancelled = false;
	return {
		promise: findNonce(salt, difficulty, () => cancelled).then((nonce) => {
			if (nonce === null) throw new Error('cancelled');
			return nonce;
		}),
		cancel: () => {
			cancelled = true;
		}
	};
}

export function startCaptcha(
	options: { minAgeMs?: number; fetchChallenge?: () => Promise<CaptchaChallenge> } = {}
): CaptchaController {
	const minAgeMs = options.minAgeMs ?? MIN_AGE_MS;
	// Default: Aufgabe der Registrierung; die Zugangsanfrage (Issue #96) nutzt einen eigenen,
	// von ALLOW_REGISTRATION unabhängigen Endpoint.
	const fetchChallenge = options.fetchChallenge ?? (() => authApi.getCaptcha());
	let disposed = false;
	let current: Promise<RegisterCaptcha | null> | null = null;
	let expiresAt = 0;
	let cancelCurrent: () => void = () => {};
	let timer: ReturnType<typeof setTimeout> | undefined;

	function begin() {
		cancelCurrent();
		cancelCurrent = () => {};
		if (timer) clearTimeout(timer);
		if (disposed) return;

		let cancelled = false;
		cancelCurrent = () => {
			cancelled = true;
		};

		const run = (async (): Promise<RegisterCaptcha | null> => {
			const challenge = await fetchChallenge();
			// Zwischenzeitlich ersetzt oder beendet: nichts mehr anfassen (sonst würde eine veraltete
			// Aufgabe den Zustand der neueren überschreiben).
			if (cancelled || disposed) throw new Error('cancelled');
			if (!challenge.enabled) return null;
			const fetchedAt = Date.now();
			const { salt = '', difficulty = 0, issued_at = 0, signature = '' } = challenge;
			const expires = challenge.expires_at ?? 0;
			expiresAt = expires;

			const delay = (expires - REFRESH_MARGIN_SECONDS) * 1000 - Date.now();
			if (!cancelled && !disposed) timer = setTimeout(begin, Math.max(delay, 0));

			const handle = solveChallenge(challenge);
			cancelCurrent = () => {
				cancelled = true;
				handle.cancel();
			};
			const nonce = await handle.promise;
			const wait = fetchedAt + minAgeMs - Date.now();
			if (wait > 0) await new Promise((resolve) => setTimeout(resolve, wait));
			return { salt, difficulty, issued_at, expires_at: expires, signature, nonce };
		})();
		// Fehler werden erst in solution() sichtbar (der Nutzer soll nicht beim Laden gestört werden).
		run.catch(() => undefined);
		current = run;
	}

	begin();

	return {
		solution() {
			if (!current || (expiresAt && Date.now() / 1000 > expiresAt - REFRESH_MARGIN_SECONDS)) {
				begin();
			}
			return current as Promise<RegisterCaptcha | null>;
		},
		refresh: begin,
		dispose() {
			disposed = true;
			cancelCurrent();
			if (timer) clearTimeout(timer);
		}
	};
}
