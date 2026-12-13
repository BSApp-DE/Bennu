import { test, expect } from './fixtures/coverage';
import { LoginPage } from './pages/LoginPage';
import { NavbarPage } from './pages/NavbarPage';
import { E2E_USER } from './fixtures/test-data';

test.describe('Authentifizierung', () => {
	test('Login mit gültigen Zugangsdaten führt zum Dashboard', async ({ page }) => {
		const loginPage = new LoginPage(page);
		await loginPage.goto();
		await loginPage.login(E2E_USER.username, E2E_USER.password);

		await expect(page).toHaveURL('/');
		const navbar = new NavbarPage(page);
		await expect(navbar.durchfuehrungLink).toBeVisible();
	});

	test('Login mit ungültigen Zugangsdaten zeigt Fehlermeldung', async ({ page }) => {
		const loginPage = new LoginPage(page);
		await loginPage.goto();
		await loginPage.login(E2E_USER.username, 'falsches-passwort');

		await loginPage.expectToast(/Ungültige Anmeldedaten/);
		await expect(page).toHaveURL(/\/login/);
	});

	test('Logout beendet die Session und leitet zum Login um', async ({ page }) => {
		const loginPage = new LoginPage(page);
		await loginPage.goto();
		await loginPage.login(E2E_USER.username, E2E_USER.password);
		await expect(page).toHaveURL('/');

		const navbar = new NavbarPage(page);
		await navbar.logout(E2E_USER.username);

		await expect(page).toHaveURL(/\/login/);
		await page.goto('/durchfuehrung');
		await expect(page).toHaveURL('/');
	});
});
