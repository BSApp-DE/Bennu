import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { LigenVerwaltungPage } from './pages/LigenVerwaltungPage';

const SUFFIX = Date.now().toString().slice(-6);
const NAME = `E2E Testliga ${SUFFIX}`;
const NAME_BEARBEITET = `${NAME} (bearbeitet)`;

test.describe('Ligen (Verwaltung CRUD)', () => {
	test('Liga anlegen, bearbeiten, Logo/Datei hochladen und löschen', async ({ authedPage }) => {
		const ligen = new LigenVerwaltungPage(authedPage);

		// Aufräumen von evtl. fehlgeschlagenen Vorläufen.
		await ligen.goto();
		for (const name of [NAME, NAME_BEARBEITET]) {
			await ligen.search(name);
			if (await ligen.rowByName(name).isVisible()) {
				await ligen.deleteRow(name);
			}
		}

		// ── Anlegen ──────────────────────────────────────────────────────────
		await ligen.gotoNeu();
		await ligen.fillForm({ name: NAME, region: 'Testregion', disziplin: 'Recurve' });
		await ligen.saveButton.click();

		await expect(authedPage).toHaveURL(/\/verwaltung\/ligen$/);
		await ligen.search(NAME);
		await expect(ligen.rowByName(NAME)).toBeVisible();

		// ── Bearbeiten ───────────────────────────────────────────────────────
		await ligen.openByName(NAME);
		await expect(authedPage.locator('#name')).toHaveValue(NAME);
		await authedPage.locator('#name').fill(NAME_BEARBEITET);
		await ligen.saveButton.click();
		await expect(authedPage).toHaveURL(/\/verwaltung\/ligen$/);
		await ligen.search(NAME_BEARBEITET);
		// Etwas großzügigeres Timeout: die Liste lädt nach der SPA-Navigation zurück auf
		// /verwaltung/ligen asynchron neu — gelegentlich braucht das minimal länger als
		// die 5s-Standardwartezeit von expect().
		await expect(ligen.rowByName(NAME_BEARBEITET)).toBeVisible({ timeout: 10000 });

		// ── Logo hochladen + entfernen ──────────────────────────────────────
		await ligen.openByName(NAME_BEARBEITET);
		const pngBuffer = Buffer.from(
			'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
			'base64'
		);
		await ligen.logoUploadInput.setInputFiles({
			name: 'logo.png',
			mimeType: 'image/png',
			buffer: pngBuffer
		});
		await expect(ligen.logoImg).toBeVisible();
		await ligen.logoDeleteButton.click();
		await expect(ligen.logoImg).toHaveCount(0);

		// ── Datei hochladen + entfernen ──────────────────────────────────────
		const dateiName = `Ausschreibung ${SUFFIX}`;
		await ligen.dateiNameInput.fill(dateiName);
		await ligen.dateiUploadInput.setInputFiles({
			name: 'ausschreibung.pdf',
			mimeType: 'application/pdf',
			buffer: Buffer.from('%PDF-1.4 test')
		});
		await expect(ligen.dateiRow(dateiName)).toBeVisible();
		await ligen.deleteDateiButton(dateiName).click();
		await expect(ligen.dateiRow(dateiName)).toHaveCount(0);

		// ── Löschen ──────────────────────────────────────────────────────────
		await ligen.goto();
		await ligen.search(NAME_BEARBEITET);
		await expect(ligen.rowByName(NAME_BEARBEITET)).toBeVisible();
		await ligen.deleteRow(NAME_BEARBEITET);
		await expect(ligen.rowByName(NAME_BEARBEITET)).toHaveCount(0);
	});
});
