import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { AboutVerwaltungPage } from './pages/AboutVerwaltungPage';

const SUFFIX = Date.now().toString().slice(-6);
const TITEL = `E2E Zeitstrahl ${SUFFIX}`;
const TITEL_BEARBEITET = `${TITEL} bearbeitet`;
const TEXT = `E2E Zeitstrahltext ${SUFFIX}`;

// Alle Schritte bauen aufeinander auf (anlegen → öffentlich sehen → bearbeiten → löschen)
test.describe.configure({ mode: 'serial' });

test.describe('Über uns (Verwaltung + öffentlicher Zeitstrahl)', () => {
	test('Admin legt einen Eintrag an, er erscheint auf /about, bearbeiten, Löschen', async ({
		authedPage,
		browser
	}) => {
		const about = new AboutVerwaltungPage(authedPage);
		const baseURL = test.info().project.use.baseURL;
		const publicCtx = await browser.newContext({ baseURL });

		// Aufräumen nach abgebrochenen früheren Läufen
		for (const t of [TITEL, TITEL_BEARBEITET]) {
			await about.deleteIfExists(t);
		}

		try {
			// ── Anlegen (Jahr 1999: bewusst weit weg von echten Einträgen) ────────
			await about.gotoNeu();
			await about.fillForm({ titel: TITEL, text: TEXT, datum: '1999-05-17' });
			await about.saveButton.click();
			await expect(authedPage).toHaveURL(/\/verwaltung\/about$/);
			await about.search(TITEL);
			await expect(about.rowByTitel(TITEL)).toContainText('17.05.1999');

			// ── Öffentliche Ansicht (ohne Login) ──────────────────────────────────
			const pub = await publicCtx.newPage();
			await pub.goto('/about');
			await expect(pub.getByRole('heading', { name: TITEL })).toBeVisible();
			await expect(pub.getByText(TEXT)).toBeVisible();
			// Einziger Eintrag in 1999 → nur die Jahreszahl
			await expect(pub.getByText('1999', { exact: true })).toBeVisible();

			// ── Bearbeiten ────────────────────────────────────────────────────────
			await about.openByTitel(TITEL);
			await about.titelInput.fill(TITEL_BEARBEITET);
			await about.saveButton.click();
			await about.expectToast(/Eintrag gespeichert/);
			await pub.reload();
			await expect(pub.getByRole('heading', { name: TITEL_BEARBEITET })).toBeVisible();

			// ── Löschen ───────────────────────────────────────────────────────────
			await about.goto();
			await about.deleteRow(TITEL_BEARBEITET);
			await about.expectToast(/Eintrag gelöscht/);
			await pub.reload();
			await expect(pub.getByText(TITEL_BEARBEITET)).toHaveCount(0);
		} finally {
			for (const t of [TITEL, TITEL_BEARBEITET]) {
				await about.deleteIfExists(t).catch(() => {});
			}
			await publicCtx.close();
		}
	});
});
