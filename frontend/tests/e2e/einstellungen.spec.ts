import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { EinstellungenPage } from './pages/EinstellungenPage';

test.describe('Einstellungen', () => {
	// Globale Einstellung (wirkt sich auf andere Tests/Seiten aus, z.B. Mannschafts-Jahr-
	// Default) — Ausgangswert merken und am Ende garantiert zurücksetzen, damit dieser Test
	// keine Nebenwirkungen für andere Specs hinterlässt.
	test('Aktuelles Sportjahr setzen und Persistenz prüfen', async ({ authedPage }) => {
		const einstellungen = new EinstellungenPage(authedPage);

		await einstellungen.goto();
		const originalValue = await einstellungen.sportjahrInput.inputValue();
		const original = Number(originalValue);
		const testValue = original + 1;

		try {
			// ── Setzen ───────────────────────────────────────────────────────────
			await einstellungen.setSportjahr(testValue);
			await einstellungen.expectToast(/erfolgreich gespeichert/);

			// ── Persistenz nach Reload prüfen ───────────────────────────────────
			await einstellungen.goto();
			await expect(einstellungen.sportjahrInput).toHaveValue(String(testValue));
		} finally {
			// ── Zurücksetzen ─────────────────────────────────────────────────────
			await einstellungen.setSportjahr(original);
			await einstellungen.expectToast(/erfolgreich gespeichert/);
			await einstellungen.goto();
			await expect(einstellungen.sportjahrInput).toHaveValue(String(original));
		}
	});
});
