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
}
