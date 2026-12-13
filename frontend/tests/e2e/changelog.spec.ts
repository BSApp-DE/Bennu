import { test, expect } from './fixtures/coverage';

test.describe('Inline-Doku /hilfe/changelog (Issue #54)', () => {
	test('Sidebar-Link → Changelog-Seite mit Versions-Banner', async ({ page }) => {
		await page.goto('/hilfe');

		await page.getByRole('link', { name: 'Changelog' }).click();
		await expect(page).toHaveURL(/\/hilfe\/changelog$/);
		await expect(page.getByRole('heading', { level: 1, name: 'Changelog' })).toBeVisible();

		await expect(page.getByText(/Aktuell läuft: v/)).toBeVisible();
	});
});
