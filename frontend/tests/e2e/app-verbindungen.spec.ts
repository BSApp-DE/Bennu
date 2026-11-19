import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { DurchfuehrungPage } from './pages/DurchfuehrungPage';
import { TESTLIGA } from './fixtures/test-data';

/**
 * Extern-App-PIN (#200/#201): Ligaleiter erzeugt einen Einmal-PIN, eine App löst ihn
 * über die Extern-API ein, die Verbindung erscheint in der Durchführung und lässt sich
 * trennen. Die Token-Gültigkeit (sofortiges 401 nach dem Trennen) prüfen die Backend-Tests:
 * die Seed-Wettkampftage liegen in der Vergangenheit, ihre Tokens wären sofort abgelaufen.
 */
test.describe('App-Verbindungen (Einmal-PIN, Trennen)', () => {
	test('PIN erzeugen, einlösen, Verbindung sehen und trennen', async ({ authedPage, request }) => {
		const durchfuehrung = new DurchfuehrungPage(authedPage);
		const geraet = `E2E-Tablet ${Date.now()}`;

		await durchfuehrung.gotoUebersicht();
		await durchfuehrung.openWettkampftag(
			TESTLIGA.veranstaltungLaufendName,
			TESTLIGA.wettkampftagOhneSpielplanTag
		);
		await expect(authedPage.getByText('App-Verbindungen')).toBeVisible();

		// ── PIN erzeugen ─────────────────────────────────────────────────────
		await authedPage.getByRole('button', { name: 'Neuen PIN erzeugen' }).click();
		const pinBox = authedPage.locator('.user-select-all');
		await expect(pinBox).toBeVisible();
		const pin = (await pinBox.innerText()).trim();
		expect(pin).toMatch(/^[A-Z2-9]{6}$/);

		// ── App löst den PIN ein (Extern-API) ────────────────────────────────
		const auth = await request.post('/api/extern/auth', {
			data: { code: pin, geraetename: geraet }
		});
		expect(auth.status()).toBe(200);
		expect((await auth.json()).access_token).toBeTruthy();

		// Zweite Einlösung desselben PIN schlägt fehl (Einmal-PIN)
		const again = await request.post('/api/extern/auth', { data: { code: pin } });
		expect(again.status()).toBe(401);

		// ── Verbindung erscheint, PIN ist verbraucht ─────────────────────────
		await authedPage.reload();
		const row = authedPage.locator('tr', { hasText: geraet });
		await expect(row).toBeVisible();
		await expect(pinBox).toHaveCount(0);

		// ── Trennen mit Bestätigung ──────────────────────────────────────────
		await row.getByRole('button', { name: 'Trennen' }).click();
		const dialog = authedPage.getByRole('dialog');
		await expect(dialog.getByText('App trennen?')).toBeVisible();
		await dialog.getByRole('button', { name: 'Trennen' }).click();
		await expect(row).toHaveCount(0);
	});
});
