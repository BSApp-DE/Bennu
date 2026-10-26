import { expect, type Page } from '@playwright/test';
import { test } from './fixtures/auth';

// Issue #113 — Rollenwechsel in der Navbar. `e2e_user` ist Staff und hat damit alle vier Rollen
// (kein eigener Seed nötig). Die zuletzt gewählte Rolle wird serverseitig gespeichert und würde
// andere Specs beeinflussen — daher stellt jeder Test am Ende wieder ADMIN her.

const toggle = (page: Page, aktiveRolle: string) =>
	page.locator('.navbar .dropdown-toggle').filter({ hasText: aktiveRolle });

async function wechsleRolle(page: Page, von: string, nach: string) {
	await toggle(page, von).click();
	await Promise.all([
		page.waitForEvent('framenavigated', (f) => f === page.mainFrame()),
		page.getByRole('button', { name: nach }).click()
	]);
	await expect(toggle(page, nach)).toBeVisible();
}

test.describe('Rollenwechsel', () => {
	test('Admin wechselt auf Ausrichter, Navigation und Rechte passen sich an, Rolle bleibt nach Reload', async ({
		authedPage: page
	}) => {
		try {
			await expect(toggle(page, 'Admin')).toBeVisible();

			await page.goto('/verwaltung');
			await expect(page.getByRole('heading', { name: 'Benutzerverwaltung' })).toBeVisible();

			await wechsleRolle(page, 'Admin', 'Ausrichter');

			await page.goto('/verwaltung');
			await expect(page.getByRole('heading', { name: 'Vereine' }).first()).toBeVisible();
			await expect(page.getByRole('heading', { name: 'Benutzerverwaltung' })).toHaveCount(0);

			await page.reload();
			await expect(toggle(page, 'Ausrichter')).toBeVisible();
		} finally {
			if (await toggle(page, 'Ausrichter').isVisible()) {
				await wechsleRolle(page, 'Ausrichter', 'Admin');
			}
		}
	});

	test('Rollenwahl ist ausgeloggt nicht sichtbar', async ({ page }) => {
		await page.goto('/');
		await expect(page.locator('.navbar .dropdown-toggle').filter({ hasText: 'Admin' })).toHaveCount(
			0
		);
		await expect(page.getByRole('link', { name: 'Anmelden' })).toBeVisible();
	});

	test('Rollenwahl funktioniert in der eingeklappten Mobile-Navbar', async ({
		authedPage: page
	}) => {
		await page.setViewportSize({ width: 375, height: 812 });
		await page.goto('/');
		await page.locator('.navbar-toggler').click();
		await expect(toggle(page, 'Admin')).toBeVisible();
	});
});
