import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { VereinePage } from './pages/VereinePage';

// Eindeutiger Suffix pro Testlauf, um Kollisionen mit Vorläufen auszuschließen.
const SUFFIX = Date.now().toString().slice(-6);
const NAME = `E2E Testverein ${SUFFIX}`;
// Vereinsname erlaubt laut Pattern nur Buchstaben/Ziffern/Leerzeichen/Bindestrich/Punkt —
// keine Klammern, daher Suffix mit Bindestrich statt "(bearbeitet)".
const NAME_BEARBEITET = `${NAME}-bearbeitet`;
const IDENTIFIER_SUFFIX = `E2E${SUFFIX}`;
const REGION = 'Testregion';

test.describe('Vereine (Verwaltung CRUD)', () => {
	test('Verein anlegen, bearbeiten, Logo hochladen/entfernen und löschen', async ({
		authedPage
	}) => {
		const vereine = new VereinePage(authedPage);

		// Aufräumen von evtl. fehlgeschlagenen Vorläufen.
		await vereine.goto();
		for (const name of [NAME, NAME_BEARBEITET]) {
			await vereine.search(name);
			if (await vereine.rowByName(name).isVisible()) {
				await vereine.deleteRow(name);
			}
		}

		// ── Anlegen ──────────────────────────────────────────────────────────
		await vereine.gotoNeu();
		await vereine.fillForm({
			name: NAME,
			identifierSuffix: IDENTIFIER_SUFFIX,
			region: REGION,
			website: 'https://example.test',
			email: 'verein@example.test'
		});
		await vereine.saveButton.click();

		await expect(authedPage).toHaveURL(/\/verwaltung\/vereine$/);
		await vereine.search(NAME);
		await expect(vereine.rowByName(NAME)).toBeVisible();

		// ── Bearbeiten ───────────────────────────────────────────────────────
		await vereine.openByName(NAME);
		await expect(authedPage.locator('#name')).toHaveValue(NAME);
		await authedPage.locator('#name').fill(NAME_BEARBEITET);
		await vereine.saveButton.click();
		await expect(authedPage).toHaveURL(/\/verwaltung\/vereine$/);
		await vereine.search(NAME_BEARBEITET);
		await expect(vereine.rowByName(NAME_BEARBEITET)).toBeVisible();

		// ── Logo hochladen + entfernen ──────────────────────────────────────
		await vereine.openByName(NAME_BEARBEITET);
		// Minimales 1×1-PNG als Inline-Buffer, kein Datei-Fixture nötig.
		const pngBuffer = Buffer.from(
			'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
			'base64'
		);
		await vereine.logoUploadInput.setInputFiles({
			name: 'logo.png',
			mimeType: 'image/png',
			buffer: pngBuffer
		});
		await expect(vereine.logoImg).toBeVisible();
		await vereine.logoDeleteButton.click();
		await expect(vereine.logoImg).toHaveCount(0);

		// ── Löschen ──────────────────────────────────────────────────────────
		await vereine.goto();
		await vereine.search(NAME_BEARBEITET);
		await expect(vereine.rowByName(NAME_BEARBEITET)).toBeVisible();
		await vereine.deleteRow(NAME_BEARBEITET);
		await expect(vereine.rowByName(NAME_BEARBEITET)).toHaveCount(0);
	});
});
