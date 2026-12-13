import { test, expect } from './fixtures/coverage';
import { test as authedTest } from './fixtures/auth';
import { NavbarPage } from './pages/NavbarPage';

test.describe('Inline-Doku /hilfe (kein Login, Issue #42)', () => {
	test('Navbar-Icon → Übersicht → Artikel', async ({ page }) => {
		// /einladung/[token] hat bewusst kein routeHelp-Mapping (Token-basierter
		// Einmal-Flow, siehe FACHLICHKEIT.md) — Icon-Klick fällt hier auf die
		// /hilfe-Übersicht zurück, statt ein kontextsensitives Modal zu öffnen.
		await page.goto('/einladung/dummy-token-123');

		const navbar = new NavbarPage(page);
		await navbar.hilfeLink.click();
		await expect(page).toHaveURL(/\/hilfe$/);
		await expect(page.getByRole('heading', { level: 1, name: 'Hilfe' })).toBeVisible();

		// Artikel erscheint unter seiner Rollen-Sektion (Besucher) — Sektion gezielt
		// über die Überschrift finden, da "Der Startbildschirm" (rollen: besucher,
		// sportleiter, ligaleiter) auch unter anderen Rollen-Sektionen auftaucht.
		const besucherSection = page
			.locator('section')
			.filter({ has: page.getByRole('heading', { level: 2, name: 'Besucher' }) });
		const artikelLink = besucherSection.getByRole('link', { name: 'Der Startbildschirm' });
		await expect(artikelLink).toBeVisible();

		await artikelLink.click();
		await expect(page).toHaveURL(/\/hilfe\/startbildschirm$/);
		await expect(
			page.getByRole('heading', { level: 1, name: 'Der Startbildschirm' })
		).toBeVisible();
		await expect(page.getByText(/Nächste Wettkampftage/)).toBeVisible();
	});

	test('unbekannter Slug liefert 404 statt Absturz', async ({ page }) => {
		await page.goto('/hilfe/nicht-vorhanden');
		await expect(page.getByRole('heading', { level: 1, name: '404' })).toBeVisible();
		await expect(page.getByText('Seite nicht gefunden')).toBeVisible();
	});
});

authedTest.describe('Kontextsensitives Hilfe-Icon (Issue #43)', () => {
	authedTest(
		'öffnet auf /verwaltung/ligen ein Modal statt zu navigieren',
		async ({ authedPage }) => {
			await authedPage.goto('/verwaltung/ligen');

			const navbar = new NavbarPage(authedPage);
			await navbar.hilfeLink.click();

			// Modal statt Seitenwechsel — URL bleibt unverändert.
			await expect(authedPage).toHaveURL(/\/verwaltung\/ligen$/);
			const dialog = authedPage.getByRole('dialog');
			await expect(dialog).toBeVisible();
			await expect(
				dialog.getByRole('heading', { level: 1, name: 'Verwaltung: Ligen' })
			).toBeVisible();

			await dialog.getByRole('link', { name: 'Zur vollständigen Hilfe' }).click();
			await expect(authedPage).toHaveURL(/\/hilfe$/);
		}
	);

	authedTest('fällt ohne Routen-Mapping auf die Hilfe-Übersicht zurück', async ({ authedPage }) => {
		await authedPage.goto('/verwaltung/benutzer');

		const navbar = new NavbarPage(authedPage);
		await navbar.hilfeLink.click();

		await expect(authedPage).toHaveURL(/\/hilfe$/);
	});
});
