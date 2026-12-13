import { test, expect } from './fixtures/coverage';
import type { Page } from '@playwright/test';
import { scanDarkSurfaces } from './helpers/darkmode-scan';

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

// Issue #109 — Smoke-Durchlauf durch die öffentlichen Seiten im Darkmode: keine großflächig
// hellen Hintergründe (harte Hellfarben) und Text-Kontrast nach WCAG AA.
const OEFFENTLICHE_SEITEN = [
	'/',
	'/ligen',
	'/vereine',
	'/news',
	'/login',
	'/zugang-anfragen',
	'/passwort-vergessen',
	'/hilfe',
	'/hilfe/changelog'
];

test.describe('Darkmode — öffentliche Seiten', () => {
	test.use({ colorScheme: 'dark' });

	for (const route of OEFFENTLICHE_SEITEN) {
		test(`${route}: keine hellen Flächen, Kontrast AA`, async ({ page }) => {
			await page.goto(route);
			await page.waitForLoadState('networkidle');
			const scan = await scanDarkSurfaces(page);
			expect(scan.theme).toBe('dark');
			expect(scan.light, 'große helle Flächen').toEqual([]);
			expect(scan.contrast, 'Text-Kontrast unter AA').toEqual([]);
		});
	}

	test('Logo in der Navbar bekommt im Darkmode keine weiße Fläche (Bennu-Logo hat eigenen Hintergrund)', async ({
		page
	}) => {
		await page.goto('/');
		const logo = page.locator('.navbar-brand img');
		await expect(logo).not.toHaveClass(/logo-surface/);
		await expect(logo).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
	});

	test('Im hellen Theme bekommt das Logo keine zusätzliche Fläche', async ({ page }) => {
		await page.addInitScript(() => localStorage.setItem('theme', 'light'));
		await page.goto('/');
		await expect(page.locator('.navbar-brand img')).toHaveCSS(
			'background-color',
			'rgba(0, 0, 0, 0)'
		);
	});
});
