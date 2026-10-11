import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { NewsVerwaltungPage } from './pages/NewsVerwaltungPage';
import { HomepagePage } from './pages/HomepagePage';

const SUFFIX = Date.now().toString().slice(-6);
const TITEL = `E2E News ${SUFFIX}`;
const TITEL_BEARBEITET = `${TITEL} bearbeitet`;
const TITEL_GEPLANT = `E2E News geplant ${SUFFIX}`;
const TEXT = `E2E Nachrichtentext ${SUFFIX}`;

// Minimales gültiges 1x1-PNG
const PNG_1X1 = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
	'base64'
);

function isoInTagen(tage: number): string {
	return new Date(Date.now() + tage * 24 * 60 * 60 * 1000).toLocaleDateString('sv-SE');
}

// Alle Schritte bauen aufeinander auf (Beitrag anlegen → öffentlich sehen → bearbeiten → löschen)
test.describe.configure({ mode: 'serial' });

test.describe('News (Verwaltung + öffentliche Ansicht)', () => {
	test('Admin legt Beiträge an, sie erscheinen öffentlich (geplante nicht), bearbeiten, Bild, Widget, Löschen', async ({
		authedPage,
		browser
	}) => {
		const news = new NewsVerwaltungPage(authedPage);
		const homepage = new HomepagePage(authedPage);
		const baseURL = test.info().project.use.baseURL;
		const publicCtx = await browser.newContext({ baseURL });
		let widgetAdded = false;

		// Aufräumen nach abgebrochenen früheren Läufen
		for (const t of [TITEL, TITEL_BEARBEITET, TITEL_GEPLANT]) {
			await news.deleteIfExists(t);
		}

		try {
			// ── Anlegen: veröffentlicht ───────────────────────────────────────────
			await news.gotoNeu();
			await news.fillForm({ titel: TITEL, text: TEXT });
			await news.saveButton.click();
			await expect(authedPage).toHaveURL(/\/verwaltung\/news$/);
			await news.search(TITEL);
			await expect(news.rowByTitel(TITEL)).toContainText('veröffentlicht');

			// ── Anlegen: geplant (Zukunftsdatum) ──────────────────────────────────
			await news.gotoNeu();
			await news.fillForm({ titel: TITEL_GEPLANT, text: TEXT, datum: isoInTagen(7) });
			await news.saveButton.click();
			await expect(authedPage).toHaveURL(/\/verwaltung\/news$/);
			await news.search(TITEL_GEPLANT);
			await expect(news.rowByTitel(TITEL_GEPLANT)).toContainText('geplant');

			// ── Öffentliche Ansicht (ohne Login) ──────────────────────────────────
			const pub = await publicCtx.newPage();
			await pub.goto('/news');
			await expect(pub.getByRole('link', { name: TITEL, exact: true })).toBeVisible();
			await expect(pub.getByText(TITEL_GEPLANT)).toHaveCount(0);
			await pub.getByRole('link', { name: TITEL, exact: true }).first().click();
			await expect(pub.getByRole('heading', { name: TITEL, level: 1 })).toBeVisible();
			await expect(pub.getByText(TEXT)).toBeVisible();

			// ── Bearbeiten + Artikelbild ──────────────────────────────────────────
			await news.openByTitel(TITEL);
			await news.titelInput.fill(TITEL_BEARBEITET);
			await news.saveButton.click();
			await news.expectToast(/Beitrag gespeichert/);

			await news.bildInput.setInputFiles({
				name: 'e2e-bild.png',
				mimeType: 'image/png',
				buffer: PNG_1X1
			});
			await expect(news.bildVorschau).toBeVisible();
			await news.bildEntfernenButton.click();
			await expect(news.bildVorschau).toHaveCount(0);

			// ── Widget auf der Startseite ─────────────────────────────────────────
			await homepage.goto();
			const initialCount = await homepage.widgetCards.count();
			await homepage.addTypeSelect.selectOption('news');
			await homepage.addButton.click();
			widgetAdded = true;
			const card = homepage.lastWidgetCard;
			await card.locator('input[id^="anzahl-"]').fill('5');
			await card.locator('button', { hasText: 'Fertig' }).click();
			await homepage.saveButton.click();
			await homepage.expectToast(/gespeichert/);

			await pub.goto('/');
			// .first(): die Startseite kann weitere (nicht vom Test angelegte) News-Widgets enthalten
			const newsCard = pub
				.locator('.card', { hasText: 'News' })
				.filter({ has: pub.getByRole('link', { name: 'Alle News anzeigen' }) })
				.first();
			await expect(newsCard.getByRole('link', { name: TITEL_BEARBEITET }).first()).toBeVisible();
			await expect(newsCard.getByText(TITEL_GEPLANT)).toHaveCount(0);
			await newsCard.getByRole('link', { name: 'Alle News anzeigen' }).click();
			await expect(pub).toHaveURL(/\/news$/);

			// Widget wieder entfernen (nur das eigene, zuletzt hinzugefügte)
			await homepage.goto();
			await homepage.lastWidgetCard.locator('button[id^="widget-delete-"]').click();
			await expect(homepage.widgetCards).toHaveCount(initialCount);
			await homepage.saveButton.click();
			await homepage.expectToast(/gespeichert/);
			widgetAdded = false;

			// ── Löschen ───────────────────────────────────────────────────────────
			await news.goto();
			await news.deleteRow(TITEL_BEARBEITET);
			await expect(news.rowByTitel(TITEL_BEARBEITET)).toHaveCount(0);
			await news.deleteRow(TITEL_GEPLANT);
			await expect(news.rowByTitel(TITEL_GEPLANT)).toHaveCount(0);

			await pub.goto('/news');
			await expect(pub.getByText(TITEL_BEARBEITET)).toHaveCount(0);
		} finally {
			// Bei einem Abbruch mittendrin keine Test-Daten zurücklassen
			await publicCtx.close();
			if (widgetAdded) {
				await homepage.goto();
				await homepage.lastWidgetCard.locator('button[id^="widget-delete-"]').click();
				await homepage.saveButton.click();
				await homepage.expectToast(/gespeichert/);
			}
			for (const t of [TITEL, TITEL_BEARBEITET, TITEL_GEPLANT]) {
				await news.deleteIfExists(t);
			}
		}
	});
});
