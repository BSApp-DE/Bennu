import { test as base } from './fixtures/coverage';
import { expect, type Page } from '@playwright/test';
import { LoginPage } from './pages/LoginPage';

// Issue #113 — Rollenwechsel in der Navbar. Ein Staff-User hat alle vier Rollen. Die zuletzt
// gewählte Rolle wird serverseitig am User gespeichert — daher nutzt dieser Spec einen eigenen User
// (`e2e_user_rollen`, seed_e2e_user.py): mit dem gemeinsamen `e2e_user` würden parallel laufende
// Specs die geänderte Rolle sehen. Jeder Test stellt am Ende wieder ADMIN her.
const ROLLEN_USER = { username: 'e2e_user_rollen', password: 'e2e-test-password' };

const test = base.extend<{ authedPage: Page }>({
	authedPage: async ({ page }, use) => {
		const loginPage = new LoginPage(page);
		await loginPage.goto();
		await loginPage.login(ROLLEN_USER.username, ROLLEN_USER.password);
		await page.waitForURL('/');
		await use(page);
	}
});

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
	test('Admin wechselt auf Ausrichter: keine Verwaltung mehr, Rolle bleibt nach Reload', async ({
		authedPage: page
	}) => {
		try {
			await expect(toggle(page, 'Admin')).toBeVisible();

			await page.goto('/verwaltung');
			await expect(page.getByRole('heading', { name: 'Benutzerverwaltung' })).toBeVisible();

			await wechsleRolle(page, 'Admin', 'Ausrichter');

			// Ein Ausrichter meldet Schützen nur über die Durchführung nach: kein Verwaltungs-Link ...
			const navbar = page.locator('.navbar');
			await expect(navbar.getByRole('link', { name: 'Durchführung' })).toBeVisible();
			await expect(navbar.getByRole('link', { name: 'Verwaltung' })).toHaveCount(0);

			// ... und auch bei direktem Aufruf keine Verwaltungsseiten (nur Fehlerseiten für ihn).
			for (const pfad of ['/verwaltung', '/verwaltung/vereine', '/verwaltung/mitglieder']) {
				await page.goto(pfad);
				await expect(page).toHaveURL(/\/$/);
			}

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
		await expect(page.locator('.navbar').getByRole('link', { name: 'Anmelden' })).toBeVisible();
	});

	test('Rollenwahl funktioniert in der eingeklappten Mobile-Navbar', async ({
		authedPage: page
	}) => {
		await page.setViewportSize({ width: 375, height: 812 });
		await page.goto('/');
		// Erst nach der Hydration klicken — sonst sind die Navbar-Handler noch nicht aktiv.
		await page.waitForLoadState('networkidle');
		await page.locator('.navbar-toggler').click();
		await expect(toggle(page, 'Admin')).toBeVisible();
	});
});
