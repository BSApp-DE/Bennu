import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { VeranstaltungenPage } from './pages/VeranstaltungenPage';
import { TESTLIGA } from './fixtures/test-data';

// Sportjahr weit in der Zukunft, um Kollisionen mit den von seed_testdata
// angelegten Veranstaltungen (2023–2025) für dieselbe Liga auszuschließen.
const SPORTJAHR = 2031;
const NAME = `E2E Test Veranstaltung ${SPORTJAHR}`;
const NAME_BEARBEITET = `${NAME} (bearbeitet)`;

test.describe('Veranstaltungen (Verwaltung CRUD)', () => {
	test('Veranstaltung anlegen, bearbeiten und löschen', async ({ authedPage }) => {
		const veranstaltungen = new VeranstaltungenPage(authedPage);

		// Aufräumen, falls ein vorheriger (z. B. fehlgeschlagener) Testlauf lokal
		// bereits eine gleichnamige Veranstaltung angelegt hat — sonst bricht das
		// Anlegen mit einem 409 (Liga+Sportjahr-Dopplung) ab.
		await veranstaltungen.goto();
		for (const name of [NAME, NAME_BEARBEITET]) {
			if (await veranstaltungen.rowByName(name).isVisible()) {
				await veranstaltungen.deleteRow(name);
			}
		}

		// ── Anlegen ──────────────────────────────────────────────────────────
		await veranstaltungen.gotoNeu();
		await veranstaltungen.fillForm({
			name: NAME,
			liga: TESTLIGA.name,
			sportjahr: SPORTJAHR,
			meldedeadline: `${SPORTJAHR}-09-01`
		});
		await veranstaltungen.saveButton.click();

		await expect(authedPage).toHaveURL(/\/verwaltung\/veranstaltungen$/);
		await expect(veranstaltungen.rowByName(NAME)).toBeVisible();

		// ── Bearbeiten ───────────────────────────────────────────────────────
		await veranstaltungen.rowByName(NAME).getByRole('link').click();
		await expect(authedPage.locator('#name')).toHaveValue(NAME);
		await authedPage.locator('#name').fill(NAME_BEARBEITET);
		await veranstaltungen.saveButton.click();
		// Bearbeiten-Speichern löst keinen Toast aus (nur create redirected) — loadAll()
		// lädt die Stammdaten neu, der geänderte Name muss danach im Feld stehen bleiben.
		await expect(authedPage.locator('#name')).toHaveValue(NAME_BEARBEITET);

		// ── Löschen ──────────────────────────────────────────────────────────
		await veranstaltungen.goto();
		await expect(veranstaltungen.rowByName(NAME_BEARBEITET)).toBeVisible();
		await veranstaltungen.deleteRow(NAME_BEARBEITET);
		await expect(veranstaltungen.rowByName(NAME_BEARBEITET)).toHaveCount(0);
	});
});
