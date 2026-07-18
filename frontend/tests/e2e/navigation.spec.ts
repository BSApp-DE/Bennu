import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { NavbarPage } from './pages/NavbarPage';

test.describe('Navigation & Responsiveness', () => {
	test('Hauptnavigation: alle primären Routen sind erreichbar', async ({ authedPage }) => {
		const navbar = new NavbarPage(authedPage);

		await navbar.ligenLink.click();
		await expect(authedPage).toHaveURL(/\/ligen$/);

		await navbar.vereineLink.click();
		await expect(authedPage).toHaveURL(/\/vereine$/);

		await navbar.verwaltungLink.click();
		await expect(authedPage).toHaveURL(/\/verwaltung$/);

		await navbar.durchfuehrungLink.click();
		await expect(authedPage).toHaveURL(/\/durchfuehrung$/);
	});

	test('Kernfunktionen sind auf Mobilbreite (375px) nutzbar', async ({ authedPage }) => {
		await authedPage.setViewportSize({ width: 375, height: 812 });
		await authedPage.goto('/');

		const navbar = new NavbarPage(authedPage);
		await expect(navbar.toggler).toBeVisible();
		await navbar.expandMobileNav();
		await expect(navbar.ligenLink).toBeVisible();

		await navbar.ligenLink.click();
		await expect(authedPage).toHaveURL(/\/ligen$/);
		await expect(
			authedPage.getByRole('heading', { level: 1, name: 'Ligaübersicht' })
		).toBeVisible();
	});
});
