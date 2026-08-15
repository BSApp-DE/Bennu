import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für /verwaltung/einstellungen (aktuell nur Sportjahr-Sektion). */
export class EinstellungenPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/verwaltung/einstellungen');
	}

	get sportjahrInput() {
		return this.page.locator('#aktuelles_sportjahr');
	}

	get saveButton() {
		return this.page.getByRole('button', { name: /\bSpeichern$/ });
	}

	async setSportjahr(value: number) {
		await this.sportjahrInput.fill(String(value));
		await this.saveButton.click();
	}
}
