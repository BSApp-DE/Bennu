import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { DruckvorlagenPage } from './pages/DruckvorlagenPage';

const SUFFIX = Date.now().toString().slice(-6);
const NAME = `E2E Testvorlage ${SUFFIX}`;

test.describe('Druckvorlagen-Editor (Issue #4)', () => {
	test('Vorlage anlegen, Platzhalter-Katalog prüfen, löschen', async ({ authedPage }) => {
		const druckvorlagen = new DruckvorlagenPage(authedPage);

		// Aufräumen von evtl. fehlgeschlagenen Vorläufen.
		await druckvorlagen.goto();
		await authedPage.getByPlaceholder('Suchen…').fill(NAME);
		if (await druckvorlagen.rowByName(NAME).isVisible()) {
			await druckvorlagen.deleteRow(NAME);
		}

		// ── Anlegen ──────────────────────────────────────────────────────────
		await druckvorlagen.gotoNeu();
		await druckvorlagen.nameInput.fill(NAME);
		await druckvorlagen.typSelect.selectOption('rueckennummern');
		await druckvorlagen.sichtbarkeitSelect.selectOption('privat');

		// pdfme-Designer-Canvas selbst wird nicht bedient (kein Standard-DOM) — nur der
		// umgebende Toolbar (Platzhalter/Speichern) wird getestet.
		await expect(authedPage.locator('.pdf-designer-container')).toBeVisible();

		await druckvorlagen.designerSaveButton.click();
		await druckvorlagen.expectToast(/gespeichert/);
		// Nach dem Anlegen redirect auf /verwaltung/druckvorlagen/{id} — Name bleibt im Formular.
		await expect(druckvorlagen.nameInput).toHaveValue(NAME);

		// ── Platzhalter-Katalog ──────────────────────────────────────────────
		await druckvorlagen.platzhalterButton.click();
		await expect(druckvorlagen.platzhalterModal).toBeVisible();
		// Rückennummern-Katalog enthält u.a. den Platzhalter "vorname".
		await expect(
			druckvorlagen.platzhalterModal.locator('code', { hasText: 'vorname' })
		).toBeVisible();
		// Copy-Button vorhanden (Klick wird nicht geprüft — erfordert Clipboard-Permission).
		await expect(druckvorlagen.platzhalterModal.getByRole('button').first()).toBeVisible();
		await authedPage.keyboard.press('Escape');

		// ── In der Liste sichtbar ────────────────────────────────────────────
		await druckvorlagen.goto();
		await authedPage.getByPlaceholder('Suchen…').fill(NAME);
		await expect(druckvorlagen.rowByName(NAME)).toBeVisible();

		// ── Löschen ──────────────────────────────────────────────────────────
		await druckvorlagen.deleteRow(NAME);
		await expect(druckvorlagen.rowByName(NAME)).toHaveCount(0);
	});

	test('Standard-Vorlage duplizieren', async ({ authedPage }) => {
		const druckvorlagen = new DruckvorlagenPage(authedPage);

		await druckvorlagen.goto();
		await druckvorlagen.typFilterSelect.selectOption('rueckennummern');
		// Standard-Vorlage für "Rückennummern" duplizieren (von seed_druckvorlagen angelegt,
		// heißt "Standard-rueckennummern" — Name enthält "Standard" als Namenskonvention,
		// daher gezielt über das "Standard"-Badge statt Zeilentext identifizieren).
		const standardRow = authedPage
			.locator('tr')
			.filter({ has: authedPage.locator('.badge', { hasText: 'Standard' }) })
			.first();
		await expect(standardRow).toBeVisible();
		await standardRow.locator('button[id^="duplizieren-druckvorlage-"]').click();
		await druckvorlagen.expectToast(/dupliziert/);

		// Duplikat trägt automatisch generierten Namen mit "(Kopie)" — eindeutig identifizierbar,
		// anders als "Standard" (das im Namen der Original-Vorlage bereits vorkommt).
		const kopieRow = authedPage.locator('tr', { hasText: '(Kopie)' });
		await expect(kopieRow).toBeVisible({ timeout: 10000 });

		// Aufräumen: das Duplikat wieder löschen.
		await kopieRow.locator('button[id^="delete-druckvorlage-"]').click();
		await authedPage.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
		await expect(kopieRow).toHaveCount(0);
	});
});
