import { test, expect } from '@playwright/test';
import { NavbarPage } from './pages/NavbarPage';

test.describe('Inline-Doku /hilfe (kein Login, Issue #42)', () => {
	test('Navbar-Icon → Übersicht → Artikel', async ({ page }) => {
		await page.goto('/');

		const navbar = new NavbarPage(page);
		await navbar.hilfeLink.click();
		await expect(page).toHaveURL(/\/hilfe$/);
		await expect(page.getByRole('heading', { level: 1, name: 'Hilfe' })).toBeVisible();

		// Platzhalter-Artikel erscheint unter seiner Rollen-Sektion (Besucher).
		const artikelLink = page.getByRole('link', { name: 'Beispiel-Bereich' });
		await expect(artikelLink).toBeVisible();

		await artikelLink.click();
		await expect(page).toHaveURL(/\/hilfe\/beispiel$/);
		await expect(page.getByRole('heading', { level: 1, name: 'Beispiel-Bereich' })).toBeVisible();
		await expect(page.getByText(/Platzhalter-Artikel/)).toBeVisible();
	});

	test('unbekannter Slug liefert 404 statt Absturz', async ({ page }) => {
		await page.goto('/hilfe/nicht-vorhanden');
		await expect(page.getByRole('heading', { level: 1, name: '404' })).toBeVisible();
		await expect(page.getByText('Seite nicht gefunden')).toBeVisible();
	});
});
