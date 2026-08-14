import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

export class LoginPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/login');
	}

	get usernameInput() {
		return this.page.locator('#username');
	}

	get passwordInput() {
		return this.page.locator('#password');
	}

	get submitButton() {
		return this.page.getByRole('button', { name: 'Anmelden' });
	}

	async login(username: string, password: string) {
		await this.usernameInput.fill(username);
		await this.passwordInput.fill(password);
		await this.submitButton.click();
	}

	// ── MFA-Schritt (Issue #1) ───────────────────────────────────────────────

	get mfaCodeInput() {
		return this.page.locator('#mfa-code');
	}

	get mfaVerifyButton() {
		return this.page.getByRole('button', { name: 'Code bestätigen' });
	}

	get mfaBackButton() {
		return this.page.getByRole('button', { name: 'Zurück zur Anmeldung' });
	}

	get mfaResendButton() {
		return this.page.getByRole('button', { name: 'Code erneut senden' });
	}

	get mfaMailHint() {
		return this.page.getByText('Ein 6-stelliger Code wurde an deine E-Mail-Adresse gesendet.');
	}

	get mfaTotpHint() {
		return this.page.getByText('Gib den 6-stelligen Code aus deiner Authenticator-App ein.');
	}

	async enterMfaCode(code: string) {
		await this.mfaCodeInput.fill(code);
		await this.mfaVerifyButton.click();
	}
}
