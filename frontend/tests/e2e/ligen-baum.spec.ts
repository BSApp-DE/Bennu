import { test, expect } from './fixtures/coverage';
import type { Page } from '@playwright/test';
import { TESTLIGA } from './fixtures/test-data';

// Hierarchie aus seed_testdata: Testliga Recurve → Unterliga A Recurve → Unterliga B Recurve
const UNTERLIGA_A = 'Unterliga A Recurve';

// Der Name der Zeilen-Buttons kann durch das Logo-Platzhalter-Icon ein führendes Icon-Zeichen (Bootstrap-Icons-Glyphe)
// tragen — daher Regex statt `exact: true` (siehe CLAUDE.md, E2E-Konventionen).
function mainButton(page: Page, name: string) {
	return page.getByRole('button', { name: new RegExp(`^\\W*${name}$`) });
}

function row(page: Page, name: string) {
	return page.locator('[role="treeitem"]').filter({ has: mainButton(page, name) });
}

test.describe('Ligaübersicht als Baum (Desktop, kein Login)', () => {
	test('Aufklappen, Auswahl im Detailpanel, Details-Link, Deep-Link', async ({ page }) => {
		await page.goto('/ligen');
		await expect(page.getByRole('heading', { level: 1, name: 'Ligaübersicht' })).toBeVisible();
		await expect(page.getByText('Liga auswählen')).toBeVisible();

		// Unterligen sind zunächst zu
		await expect(row(page, UNTERLIGA_A)).toHaveCount(0);
		await row(page, TESTLIGA.name).getByRole('button', { name: 'Aufklappen' }).click();
		await expect(row(page, UNTERLIGA_A)).toBeVisible();

		// Auswahl zeigt die Details rechts und schreibt ?liga= in die URL
		await mainButton(page, UNTERLIGA_A).click();
		await expect(page.getByRole('heading', { level: 2, name: UNTERLIGA_A })).toBeVisible();
		await expect(page).toHaveURL(/[?&]liga=\d+/);
		const ligaId = new URL(page.url()).searchParams.get('liga')!;
		await expect(row(page, UNTERLIGA_A)).toHaveAttribute('aria-selected', 'true');

		// Details-Link öffnet die eigenständige Seite (Reiter Überblick)
		await row(page, UNTERLIGA_A)
			.getByRole('link', { name: /Details/ })
			.click();
		await expect(page).toHaveURL(new RegExp(`/ligen/${ligaId}$`));
		await expect(page.getByRole('heading', { level: 1, name: UNTERLIGA_A })).toBeVisible();
		await expect(page.getByRole('button', { name: /Überblick/ })).toHaveClass(/active/);

		// Deep-Link: Elternkette aufgeklappt, Liga markiert, Reiter aktiv
		await page.goto(`/ligen?liga=${ligaId}&tab=ergebnisse`);
		await expect(row(page, UNTERLIGA_A)).toHaveAttribute('aria-selected', 'true');
		await expect(page.getByRole('button', { name: /Ergebnisse/ })).toHaveClass(/active/);
	});

	test('Seitenleiste lässt sich ein- und ausklappen und bleibt nach Reload eingeklappt', async ({
		page
	}) => {
		await page.goto('/ligen');
		await expect(page.getByRole('tree')).toBeVisible();

		await page.getByRole('button', { name: 'Navigation einklappen' }).click();
		await expect(page.getByRole('tree')).toHaveCount(0);

		await page.reload();
		await expect(page.getByRole('button', { name: 'Navigation ausklappen' })).toBeVisible();
		await expect(page.getByRole('tree')).toHaveCount(0);

		await page.getByRole('button', { name: 'Navigation ausklappen' }).click();
		await expect(page.getByRole('tree')).toBeVisible();
	});
});
