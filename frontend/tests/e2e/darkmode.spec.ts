import { test, expect, type Page } from '@playwright/test';

// Issue #108 — Theme-Umschalter (Hell / Dunkel / System). Reine Frontend-Funktion, daher ohne
// Login (Gast) testbar.

const html = (page: Page) => page.locator('html');

// Erst nach der Hydration (networkidle) klicken — sonst sind die Dropdown-Handler noch nicht aktiv.
async function oeffneStartseite(page: Page) {
	await page.goto('/');
	await page.waitForLoadState('networkidle');
}

async function waehle(page: Page, label: 'Hell' | 'Dunkel' | 'System') {
	await page.getByRole('button', { name: 'Farbschema' }).click();
	await page.getByRole('button', { name: label }).click();
}

test.describe('Darkmode', () => {
	test.describe('System hell', () => {
		test.use({ colorScheme: 'light' });

		test('Default ist System und folgt dem hellen Betriebssystem', async ({ page }) => {
			await oeffneStartseite(page);
			await expect(html(page)).toHaveAttribute('data-bs-theme', 'light');
		});

		test('Dunkel wählen wirkt sofort und bleibt nach Reload ohne Aufblitzen erhalten', async ({
			page
		}) => {
			await oeffneStartseite(page);
			await waehle(page, 'Dunkel');
			await expect(html(page)).toHaveAttribute('data-bs-theme', 'dark');

			// Nach dem Reload muss das Theme schon bei DOMContentLoaded stehen (Inline-Skript),
			// nicht erst nach der Hydration.
			await page.reload({ waitUntil: 'domcontentloaded' });
			expect(await html(page).getAttribute('data-bs-theme')).toBe('dark');
			await expect(html(page)).toHaveAttribute('data-bs-theme', 'dark');
		});

		test('Hell nach Dunkel gewählt bleibt nach Reload gespeichert', async ({ page }) => {
			await oeffneStartseite(page);
			await waehle(page, 'Dunkel');
			await waehle(page, 'Hell');
			await expect(html(page)).toHaveAttribute('data-bs-theme', 'light');
			await page.reload();
			await expect(html(page)).toHaveAttribute('data-bs-theme', 'light');
		});

		test('Ungültiger gespeicherter Wert fällt auf System zurück', async ({ page }) => {
			await page.addInitScript(() => localStorage.setItem('theme', 'kaputt'));
			await oeffneStartseite(page);
			await expect(html(page)).toHaveAttribute('data-bs-theme', 'light');
			await page.getByRole('button', { name: 'Farbschema' }).click();
			await expect(page.getByRole('button', { name: 'System' })).toHaveClass(/active/);
		});
	});

	test.describe('System dunkel', () => {
		test.use({ colorScheme: 'dark' });

		test('Default ist System und folgt dem dunklen Betriebssystem', async ({ page }) => {
			await oeffneStartseite(page);
			await expect(html(page)).toHaveAttribute('data-bs-theme', 'dark');
		});

		test('Im Modus System folgt die Seite einem Wechsel des Betriebssystems live', async ({
			page
		}) => {
			await oeffneStartseite(page);
			await expect(html(page)).toHaveAttribute('data-bs-theme', 'dark');
			await page.emulateMedia({ colorScheme: 'light' });
			await expect(html(page)).toHaveAttribute('data-bs-theme', 'light');
		});

		test('Bei fester Auswahl wird ein Wechsel des Betriebssystems ignoriert', async ({ page }) => {
			await oeffneStartseite(page);
			await waehle(page, 'Dunkel');
			await page.emulateMedia({ colorScheme: 'light' });
			await expect(html(page)).toHaveAttribute('data-bs-theme', 'dark');
		});
	});

	test('Umschalter ist auch in der eingeklappten Mobile-Navbar erreichbar', async ({ page }) => {
		await page.setViewportSize({ width: 375, height: 812 });
		await oeffneStartseite(page);
		await page.locator('.navbar-toggler').click();
		await waehle(page, 'Dunkel');
		await expect(html(page)).toHaveAttribute('data-bs-theme', 'dark');
	});
});
