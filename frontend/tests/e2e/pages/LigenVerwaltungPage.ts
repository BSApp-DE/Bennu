import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für /verwaltung/ligen (Liste + Anlegen/Bearbeiten/Löschen, Logo, Dateien). */
export class LigenVerwaltungPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/verwaltung/ligen');
	}

	async gotoNeu() {
		await this.page.goto('/verwaltung/ligen/neu');
	}

	rowByName(name: string) {
		return this.page.locator('tr', { hasText: name });
	}

	async search(text: string) {
		await this.page.getByPlaceholder('Suchen…').fill(text);
	}

	async fillForm(opts: { name: string; region: string; disziplin: string }) {
		await this.page.locator('#name').fill(opts.name);
		await this.page.locator('#region').selectOption({ label: opts.region });
		await this.page.locator('#disziplin').selectOption({ label: opts.disziplin });
	}

	get saveButton() {
		return this.page.getByRole('button', { name: /\bSpeichern$/ });
	}

	async deleteRow(name: string) {
		await this.search(name);
		const row = this.rowByName(name);
		await row
			.getByRole('button')
			.filter({ has: this.page.locator('.bi-trash') })
			.click();
		await this.page.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
	}

	async openByName(name: string) {
		await this.goto();
		await this.search(name);
		await this.rowByName(name).locator('a[id^="edit-liga-"]').click();
	}

	// ── Logo (nur bei bestehender Liga) — accept-Attribut enthält "svg", das
	// Dateien-Upload-Feld nicht, damit lassen sich die zwei Datei-Inputs unterscheiden.
	get logoUploadInput() {
		return this.page.locator('input[type="file"][accept*="svg"]');
	}

	get logoDeleteButton() {
		return this.page.getByRole('button', { name: /Logo entfernen/ });
	}

	get logoImg() {
		// Nicht einfach "img[alt]" — die Navbar hat ebenfalls ein <img alt="…">.
		// Das Liga-Logo trägt sein object-fit:contain-Styling inline.
		return this.page.locator('img[style*="object-fit:contain"]');
	}

	// ── Dateien (nur bei bestehender Liga) ────────────────────────────────────

	get dateiNameInput() {
		return this.page.getByPlaceholder('z. B. Ausschreibung 2025');
	}

	get dateiUploadInput() {
		return this.page.locator('input[type="file"]:not([accept*="svg"])');
	}

	dateiRow(name: string) {
		return this.page.locator('li', { hasText: name });
	}

	deleteDateiButton(name: string) {
		return this.dateiRow(name)
			.getByRole('button')
			.filter({ has: this.page.locator('.bi-trash') });
	}
}
