import { test, expect } from './fixtures/coverage';
import { LoginPage } from './pages/LoginPage';
import { NavbarPage } from './pages/NavbarPage';
import { E2E_USER } from './fixtures/test-data';

// Issue #16 — Multi-Tab-Race beim rotierenden Refresh-Token-Cookie: zwei Tabs, die (fast)
// gleichzeitig den Access-Token via Cookie erneuern, konnten sich vorher gegenseitig
// aussperren (der zweite Request war mit dem vom ersten Tab bereits rotierten, jetzt
// blacklisted Token unterwegs → 401, Tab erscheint fälschlich ausgeloggt). Fix in
// auth.svelte.ts über navigator.locks + BroadcastChannel.

test.describe('Multi-Tab-Auth', () => {
	test('zwei Tabs, die gleichzeitig neu laden, bleiben beide eingeloggt', async ({ context }) => {
		const page1 = await context.newPage();
		const loginPage = new LoginPage(page1);
		await loginPage.goto();
		await loginPage.login(E2E_USER.username, E2E_USER.password);
		await page1.waitForURL('/');

		// Zweiter Tab im selben Context — teilt sich den Refresh-Token-Cookie mit Tab 1.
		const page2 = await context.newPage();
		await page2.goto('/');
		await expect(new NavbarPage(page2).durchfuehrungLink).toBeVisible();

		// Beide Tabs gleichzeitig neu laden: löst in beiden nahezu zeitgleich einen
		// Cookie-Refresh aus — genau das Race aus Issue #16.
		await Promise.all([page1.reload(), page2.reload()]);

		// Beide Tabs müssen weiterhin eingeloggt sein (Navbar-Link nur für authentifizierte
		// User sichtbar) — keiner darf durch das Race auf /login umgeleitet worden sein.
		await expect(new NavbarPage(page1).durchfuehrungLink).toBeVisible();
		await expect(new NavbarPage(page2).durchfuehrungLink).toBeVisible();
		await expect(page1).not.toHaveURL(/\/login/);
		await expect(page2).not.toHaveURL(/\/login/);
	});
});
