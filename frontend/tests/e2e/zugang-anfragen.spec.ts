import { test, expect } from './fixtures/coverage';
import { LoginPage } from './pages/LoginPage';
import { ZugangAnfragenPage } from './pages/ZugangAnfragenPage';

const SUFFIX = Date.now().toString().slice(-6);

test.describe('Zugangsanfrage Ligaleiter (öffentlich)', () => {
	test('Link von /login führt ohne Login zur Seite', async ({ page }) => {
		const login = new LoginPage(page);
		await login.goto();
		await page.getByRole('link', { name: 'Zugang als Ligaleiter anfragen' }).click();
		await expect(page).toHaveURL(/\/zugang-anfragen$/);
		const zugang = new ZugangAnfragenPage(page);
		await expect(zugang.nameInput).toBeVisible();
		await expect(zugang.ligaSelect).toHaveValue('');
		await expect(zugang.submitButton).toBeDisabled();
	});

	test('Formular ausfüllen und absenden zeigt die Bestätigung und leert das Formular', async ({
		page
	}) => {
		const zugang = new ZugangAnfragenPage(page);
		await zugang.goto();
		await zugang.fillForm({
			name: `E2E Anfrage ${SUFFIX}`,
			email: `e2e-anfrage-${SUFFIX}@example.org`,
			telefon: '+49 170 1234567',
			region: 'E2E-Region',
			nachricht: `Bitte um Zugang als Ligaleiter (E2E ${SUFFIX}).`
		});
		await expect(zugang.submitButton).toBeEnabled();
		await zugang.submitButton.click();

		// Mit aktivem Captcha (lokal) dauert die Sicherheitsprüfung einige Sekunden.
		await expect(zugang.erfolgsMeldung).toContainText(
			'Deine Anfrage wurde an die Administratoren gesendet',
			{
				timeout: 60_000
			}
		);
		await expect(zugang.nameInput).toHaveValue('');
		await expect(zugang.regionInput).toHaveValue('');
		await expect(zugang.submitButton).toBeDisabled();
	});
});
