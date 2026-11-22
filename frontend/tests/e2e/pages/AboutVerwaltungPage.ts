import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für /verwaltung/about (Liste + Formular der Zeitstrahl-Einträge). */
export class AboutVerwaltungPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/verwaltung/about');
		await this.page.getByRole('heading', { name: 'Über uns verwalten' }).waitFor();
	}

	async gotoNeu() {
		await this.page.goto('/verwaltung/about/neu');
		await this.titelInput.waitFor();
	}

	rowByTitel(titel: string) {
		return this.page.locator('tr', { hasText: titel });
	}

	async search(text: string) {
		await this.page.getByPlaceholder('Suchen…').fill(text);
	}

	get titelInput() {
		return this.page.locator('#titel');
	}

	get datumInput() {
		return this.page.locator('#datum');
	}

	get textEditor() {
		return this.page.locator('.ProseMirror');
	}

	/** Titel, Text und Datum (YYYY-MM-DD) ausfüllen. */
	async fillForm(opts: { titel: string; text: string; datum: string }) {
		await this.titelInput.fill(opts.titel);
		await this.textEditor.fill(opts.text);
		await this.datumInput.fill(opts.datum);
	}

	get saveButton() {
		return this.page.getByRole('button', { name: /\bSpeichern$/ });
	}

	async openByTitel(titel: string) {
		await this.goto();
		await this.search(titel);
		await this.rowByTitel(titel).locator('a[id^="edit-about-"]').click();
		await this.titelInput.waitFor();
	}

	async deleteRow(titel: string) {
		await this.search(titel);
		await this.rowByTitel(titel)
			.getByRole('button')
			.filter({ has: this.page.locator('.bi-trash') })
			.click();
		await this.page.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
	}

	/** Löscht übrig gebliebene Einträge früherer (abgebrochener) Läufe. */
	async deleteIfExists(titel: string) {
		await this.goto();
		await this.search(titel);
		if (await this.rowByTitel(titel).first().isVisible()) {
			await this.deleteRow(titel);
			await this.rowByTitel(titel).first().waitFor({ state: 'detached' });
		}
	}
}
