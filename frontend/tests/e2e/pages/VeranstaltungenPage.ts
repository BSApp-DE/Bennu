import type { Page } from '@playwright/test';
import { expect } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für /verwaltung/veranstaltungen (Liste + Anlegen/Bearbeiten/Löschen). */
export class VeranstaltungenPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/verwaltung/veranstaltungen');
	}

	async gotoNeu() {
		await this.page.goto('/verwaltung/veranstaltungen/neu');
	}

	rowByName(name: string) {
		return this.page.locator('tr', { hasText: name });
	}

	async fillForm(opts: { name: string; liga: string; sportjahr: number; meldedeadline: string }) {
		await this.page.locator('#name').fill(opts.name);
		await this.page.locator('#liga').selectOption({ label: opts.liga });
		await this.page.locator('#sportjahr').fill(String(opts.sportjahr));
		await this.page.locator('#meldedeadline').fill(opts.meldedeadline);
		// Ligaleiter ist vorbelegt (aktueller User) sobald die Nutzerliste geladen ist.
		await expect(this.page.locator('#ligaleiter')).not.toHaveValue('');
	}

	get saveButton() {
		// Regex statt exact:true — die Schaltfläche enthält ein Icon-Glyph vor dem Text,
		// exact:true würde daran scheitern. \bSpeichern$ (Großschreibung, Zeilenende)
		// grenzt zugleich sauber gegen den separaten "Standardvorlagen speichern"-Button ab.
		return this.page.getByRole('button', { name: /\bSpeichern$/ });
	}

	async deleteRow(name: string) {
		const row = this.rowByName(name);
		await row
			.getByRole('button')
			.filter({ has: this.page.locator('.bi-trash') })
			.click();
		// Scoped auf role=dialog (ConfirmModal) — sonst mehrdeutig mit anderen
		// Buttons, deren Name das Wort "löschen" als Teilstring enthält.
		await this.page.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
	}
}
