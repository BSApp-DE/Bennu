import { test, expect } from './fixtures/coverage';
import type { Page } from '@playwright/test';

// Smoke-Test (Issue #216): Telegram-Abo-Button auf den öffentlichen Liga-/Vereinsseiten.
// Der Button erscheint nur, wenn /api/config einen Bot-Namen liefert — im Dev-Setup ist
// kein Bot konfiguriert, daher wird /api/config gemockt (kein Telegram-Kontakt).
async function mockConfig(page: Page, botUsername: string | null) {
	await page.route('**/api/config', async (route) => {
		const res = await route.fetch();
		const body = await res.json();
		await route.fulfill({
			response: res,
			json: { ...body, telegram_bot_username: botUsername }
		});
	});
}

// Direkt-URL der ersten vorhandenen Liga/des ersten Vereins — unabhängig von Seed-Daten.
async function firstId(page: Page, resource: 'ligen' | 'vereine'): Promise<number> {
	const res = await page.request.get(`/api/public/${resource}`);
	expect(res.ok()).toBeTruthy();
	const list = (await res.json()) as { id: number }[];
	expect(list.length).toBeGreaterThan(0);
	return list[0].id;
}

test.describe('Telegram-Abo-Button (öffentlich)', () => {
	test('Liga-Seite: Button und Datenschutzhinweis sichtbar', async ({ page }) => {
		await mockConfig(page, 'test_liga_bot');
		const id = await firstId(page, 'ligen');
		await page.goto(`/ligen/${id}`);

		const button = page.getByRole('button', { name: 'Per Telegram abonnieren' });
		await expect(button).toBeVisible();
		await button.click();
		await expect(page.getByText('Gespeichert wird ausschließlich')).toBeVisible();
		await expect(page.getByRole('link', { name: 'Weiter zu Telegram' })).toHaveAttribute(
			'href',
			/^https:\/\/t\.me\/test_liga_bot\?start=liga_\d+$/
		);
	});

	test('Vereins-Seite: Button sichtbar', async ({ page }) => {
		await mockConfig(page, 'test_liga_bot');
		const id = await firstId(page, 'vereine');
		await page.goto(`/vereine/${id}`);
		await expect(page.getByRole('button', { name: 'Per Telegram abonnieren' })).toBeVisible();
	});

	test('Ohne Bot-Konfiguration ist kein Button da', async ({ page }) => {
		await mockConfig(page, null);
		const id = await firstId(page, 'ligen');
		await page.goto(`/ligen/${id}`);
		await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
		await expect(page.getByRole('button', { name: 'Per Telegram abonnieren' })).toHaveCount(0);
	});
});
