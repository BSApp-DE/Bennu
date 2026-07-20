import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für /nachrichten und /nachrichten/neu. */
export class NachrichtenPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/nachrichten');
	}

	async gotoNeu() {
		await this.page.goto('/nachrichten/neu');
	}

	get empfaengerHinzufuegenSelect() {
		return this.page.locator('#empfaenger-hinzufuegen');
	}

	get betreffInput() {
		return this.page.locator('#betreff');
	}

	get editor() {
		return this.page.locator('.editor-content .ProseMirror');
	}

	get sendButton() {
		return this.page.getByRole('button', { name: 'Senden' });
	}

	async sendeNachricht(opts: { empfaenger: string; betreff: string; text: string }) {
		// e2e_user ist Staff -> Mehrfachempfänger-Chips-UI (#empfaenger-hinzufuegen), nicht das
		// einfache #empfaenger-Select (Issue #122/#132).
		await this.addChip(opts.empfaenger);
		await this.betreffInput.fill(opts.betreff);
		await this.editor.click();
		await this.editor.pressSequentially(opts.text);
		await this.sendButton.click();
	}

	async addChip(username: string) {
		await this.empfaengerHinzufuegenSelect.selectOption({ label: username });
	}

	chip(username: string) {
		return this.page.locator('.badge', { hasText: username });
	}

	async removeChip(username: string) {
		await this.page.getByRole('button', { name: `${username} entfernen` }).click();
	}

	rowByBetreff(betreff: string) {
		return this.page.locator('tr', { hasText: betreff });
	}
}
