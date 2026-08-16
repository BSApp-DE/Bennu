import type { APIRequestContext } from '@playwright/test';

/**
 * Holt den aktuell gültigen MFA-Code für einen E2E-Test-User über den DEBUG-gated
 * Debug-Endpoint (`GET /api/auth/mfa/debug-code`, siehe accounts/api.py — Issue #1).
 * Existiert nur wenn `DEBUG=True` (Test-/Docker-E2E-Stack), liefert 404 in Produktion.
 *
 * Kurzer Retry, da der Mail-OTP-Code erst existiert, nachdem der Login-Request (der ihn
 * versendet) serverseitig vollständig abgeschlossen ist — das Backend setzt den
 * Cache-Eintrag synchron im selben Request, ein Retry fängt daher nur echte Flakiness ab,
 * keine erwartete Race Condition.
 */
export async function getDebugMfaCode(
	request: APIRequestContext,
	username: string
): Promise<string> {
	for (let attempt = 1; attempt <= 5; attempt++) {
		const res = await request.get(`/api/auth/mfa/debug-code?username=${username}`);
		if (res.ok()) {
			const { code } = (await res.json()) as { code: string | null };
			if (code) return code;
		}
		await new Promise((resolve) => setTimeout(resolve, 300));
	}
	throw new Error(`Kein MFA-Debug-Code für "${username}" erhalten (Endpoint DEBUG-only).`);
}
