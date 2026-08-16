import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { HomepagePage } from './pages/HomepagePage';

const SUFFIX = Date.now().toString().slice(-6);
const TITEL = `E2E Titel ${SUFFIX}`;
const INHALT = `E2E Inhalt ${SUFFIX}`;

test.describe('Homepage-Verwaltung', () => {
	// Bestehende Widgets bleiben unangetastet — es werden nur eigene Test-Widgets angehängt
	// und am Ende wieder entfernt, damit kein Zustand für andere Läufe/Nutzer übrig bleibt.
	test('Widgets hinzufügen, Persistenz prüfen und wieder entfernen', async ({ authedPage }) => {
		const homepage = new HomepagePage(authedPage);

		await homepage.goto();
		const initialCount = await homepage.widgetCards.count();

		// ── Text-Block-Widget hinzufügen ────────────────────────────────────
		await homepage.addWidget('text_block');
		let card = homepage.lastWidgetCard;
		await card.locator('input[id^="title-"]').fill(TITEL);
		// RichTextEditor (Tiptap) statt einfachem Textfeld — direkt in die contenteditable-Fläche tippen.
		await card.locator('.ProseMirror').fill(INHALT);
		await card.locator('button', { hasText: 'Fertig' }).click();

		// ── Wettkampftage-Widget hinzufügen ─────────────────────────────────
		await homepage.addWidget('naechste_wettkampftage');
		card = homepage.lastWidgetCard;
		await card.locator('input[id^="count-"]').fill('3');
		await card.locator('button', { hasText: 'Fertig' }).click();

		await expect(homepage.widgetCards).toHaveCount(initialCount + 2);

		// ── Speichern + Persistenz nach Reload ──────────────────────────────
		await homepage.saveButton.click();
		await homepage.expectToast(/gespeichert/);
		await homepage.goto();
		await expect(homepage.widgetCards).toHaveCount(initialCount + 2);
		await expect(authedPage.locator('.card', { hasText: TITEL })).toBeVisible();

		// ── Aufräumen: beide Test-Widgets wieder entfernen ──────────────────
		await authedPage
			.locator('.card', { hasText: TITEL })
			.locator('button[id^="widget-delete-"]')
			.click();
		await homepage.lastWidgetCard.locator('button[id^="widget-delete-"]').click();
		await expect(homepage.widgetCards).toHaveCount(initialCount);
		await homepage.saveButton.click();
		await homepage.expectToast(/gespeichert/);

		await homepage.goto();
		await expect(homepage.widgetCards).toHaveCount(initialCount);
	});
});
