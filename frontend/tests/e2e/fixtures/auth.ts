import type { Page } from '@playwright/test';
import { test as base } from './coverage';
import { LoginPage } from '../pages/LoginPage';
import { E2E_USER } from './test-data';

/**
 * Erweitert den Playwright-Test um die Fixture `authedPage`: eine Page, die
 * bereits per UI-Login (nicht via Cookie-Injection) als `e2e_user` angemeldet ist.
 * `e2e_user` hat bewusst keine E-Mail-Adresse (siehe seed_e2e_user.py), damit
 * der Login-Flow keinen MFA-Schritt auslöst.
 */
export const test = base.extend<{ authedPage: Page }>({
	authedPage: async ({ page }, use) => {
		const loginPage = new LoginPage(page);
		await loginPage.goto();
		await loginPage.login(E2E_USER.username, E2E_USER.password);
		await page.waitForURL('/');
		await use(page);
	}
});

export { expect } from '@playwright/test';
