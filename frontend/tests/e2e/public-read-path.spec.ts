import { test, expect } from './fixtures/coverage';
import { LigenPage } from './pages/LigenPage';
import { TESTLIGA } from './fixtures/test-data';

test.describe('Öffentlicher Lesepfad (kein Login)', () => {
	test('Ligen → Liga-Hub → Tabelle → Match-Detail', async ({ page }) => {
		const ligen = new LigenPage(page);
		await ligen.goto();
		await expect(page.getByRole('heading', { level: 1, name: 'Ligaübersicht' })).toBeVisible();

		await ligen.openLigaViaSuche(TESTLIGA.name);
		await expect(page.getByRole('heading', { level: 1, name: TESTLIGA.name })).toBeVisible();

		await ligen.openTab('Tabelle');
		await expect(page.getByRole('button', { name: /Tabelle/ })).toHaveClass(/active/);

		await ligen.openTab('Ergebnisse');
		await ligen.openFirstErgebnisZeile();

		await expect(ligen.matchDetailHeading).toBeVisible();
	});
});
