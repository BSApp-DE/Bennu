import { test, expect } from './fixtures/coverage';
import { LoginPage } from './pages/LoginPage';
import { NavbarPage } from './pages/NavbarPage';
import { E2E_USER_TOTP, E2E_USER_MAIL } from './fixtures/test-data';
import { getDebugMfaCode } from './fixtures/mfa';

// Issue #1 — MFA-Login-Flow (TOTP + Mail-OTP). Der aktuell gültige Code kommt über den
// DEBUG-gated Debug-Endpoint (fixtures/mfa.ts), nicht über einen echten Authenticator/
// ein echtes Mail-Postfach.

test.describe('MFA-Login', () => {
	test('Login mit TOTP-User und korrektem Code führt zum Dashboard', async ({ page, request }) => {
		const loginPage = new LoginPage(page);
		await loginPage.goto();
		await loginPage.login(E2E_USER_TOTP.username, E2E_USER_TOTP.password);

		await expect(loginPage.mfaTotpHint).toBeVisible();

		const code = await getDebugMfaCode(request, E2E_USER_TOTP.username);
		await loginPage.enterMfaCode(code);

		await expect(page).toHaveURL('/');
		const navbar = new NavbarPage(page);
		await expect(navbar.durchfuehrungLink).toBeVisible();
	});

	test('Login mit TOTP-User und falschem Code zeigt Fehlermeldung', async ({ page }) => {
		const loginPage = new LoginPage(page);
		await loginPage.goto();
		await loginPage.login(E2E_USER_TOTP.username, E2E_USER_TOTP.password);
		await expect(loginPage.mfaTotpHint).toBeVisible();

		await loginPage.enterMfaCode('000000');

		await loginPage.expectToast(/Ungültiger oder abgelaufener Code/);
		// Bleibt im MFA-Schritt, kein Redirect
		await expect(loginPage.mfaCodeInput).toBeVisible();
	});

	test('Login mit Mail-OTP-User zeigt Hinweis, Code erneut senden funktioniert', async ({
		page,
		request
	}) => {
		const loginPage = new LoginPage(page);
		await loginPage.goto();
		await loginPage.login(E2E_USER_MAIL.username, E2E_USER_MAIL.password);

		await expect(loginPage.mfaMailHint).toBeVisible();

		await loginPage.mfaResendButton.click();
		await loginPage.expectToast(/Code wurde erneut gesendet/);

		const code = await getDebugMfaCode(request, E2E_USER_MAIL.username);
		await loginPage.enterMfaCode(code);

		await expect(page).toHaveURL('/');
	});

	test('"Zurück zur Anmeldung" bricht den MFA-Schritt sauber ab', async ({ page }) => {
		const loginPage = new LoginPage(page);
		await loginPage.goto();
		await loginPage.login(E2E_USER_TOTP.username, E2E_USER_TOTP.password);
		await expect(loginPage.mfaCodeInput).toBeVisible();

		await loginPage.mfaBackButton.click();

		await expect(loginPage.usernameInput).toBeVisible();
		await expect(loginPage.passwordInput).toBeVisible();
		await expect(loginPage.mfaCodeInput).not.toBeVisible();
		await expect(page).toHaveURL(/\/login/);
	});
});
