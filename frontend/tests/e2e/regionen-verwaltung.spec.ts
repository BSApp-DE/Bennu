import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { RegionenPage } from './pages/RegionenPage';

const SUFFIX = Date.now().toString().slice(-6);
const NAME = `E2E Testregion ${SUFFIX}`;
const NAME_BEARBEITET = `${NAME} Bearbeitet`;
const KUERZEL = `E2${SUFFIX.slice(-3)}`;

test.describe('Regionen (Verwaltung CRUD)', () => {
	test('Region anlegen, bearbeiten, Logo hochladen/entfernen und löschen', async ({
		authedPage
	}) => {
		const regionen = new RegionenPage(authedPage);

		// Aufräumen von evtl. fehlgeschlagenen Vorläufen.
		await regionen.goto();
		for (const name of [NAME, NAME_BEARBEITET]) {
			if (await regionen.card(name).isVisible()) {
				await regionen.deleteRegion(name);
			}
		}

		// ── Anlegen ──────────────────────────────────────────────────────────
		await regionen.createButton.click();
		await regionen.fillModalForm({ name: NAME, kuerzel: KUERZEL, typ: 'E2E-Test' });
		await regionen.modalSaveButton.click();
		await regionen.expectToast(/wurde angelegt/);
		await expect(regionen.card(NAME)).toBeVisible();

		// Neu navigieren statt im selben DOM-Zustand weiterzuarbeiten: nach dem Schließen des
		// Anlegen-Modals blieb im manuellen Test wiederholt ein Bootstrap-Modal-Backdrop mit
		// aktiven pointer-events hängen und blockierte danach jeden weiteren Klick auf der
		// Seite — Ursache nicht abschließend geklärt, per-goto()-Navigation umgeht es zuverlässig.
		await regionen.goto();

		// ── Bearbeiten ───────────────────────────────────────────────────────
		await regionen.openEdit(NAME);
		await authedPage.locator('#region-name').fill(NAME_BEARBEITET);
		await regionen.modalSaveButton.click();
		await regionen.expectToast(/wurde gespeichert/);
		await expect(regionen.card(NAME_BEARBEITET)).toBeVisible();
		await regionen.goto();

		// ── Logo hochladen + entfernen ──────────────────────────────────────
		const pngBuffer = Buffer.from(
			'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
			'base64'
		);
		await regionen.logoUploadInput(NAME_BEARBEITET).setInputFiles({
			name: 'logo.png',
			mimeType: 'image/png',
			buffer: pngBuffer
		});
		await expect(regionen.logoImg(NAME_BEARBEITET)).toBeVisible();
		await regionen.logoDeleteButton(NAME_BEARBEITET).click();
		await expect(regionen.logoImg(NAME_BEARBEITET)).toHaveCount(0);

		// ── Löschen ──────────────────────────────────────────────────────────
		await regionen.deleteRegion(NAME_BEARBEITET);
		await regionen.expectToast(/wurde gelöscht/);
		await expect(regionen.card(NAME_BEARBEITET)).toHaveCount(0);
	});
});
