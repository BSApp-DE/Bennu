import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für die öffentliche Seite /zugang-anfragen (Ligaleiter-Zugangsanfrage). */
export class ZugangAnfragenPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/zugang-anfragen');
		await this.nameInput.waitFor();
	}

	get nameInput() {
		return this.page.locator('#name');
	}

	get emailInput() {
		return this.page.locator('#email');
	}

	get telefonInput() {
		return this.page.locator('#telefon');
	}

	get regionInput() {
		return this.page.locator('#region');
	}

	get ligaSelect() {
		return this.page.locator('#liga');
	}

	get nachrichtEditor() {
		return this.page.locator('.ProseMirror');
	}

	get submitButton() {
		return this.page.getByRole('button', { name: /Anfrage senden/ });
	}

	get erfolgsMeldung() {
		return this.page.locator('.alert-success');
	}

	async fillForm(opts: {
		name: string;
		email: string;
		region: string;
		nachricht: string;
		telefon?: string;
	}) {
		await this.nameInput.fill(opts.name);
		await this.emailInput.fill(opts.email);
		if (opts.telefon) await this.telefonInput.fill(opts.telefon);
		await this.regionInput.fill(opts.region);
		await this.nachrichtEditor.fill(opts.nachricht);
	}
}
