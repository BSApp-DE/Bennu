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

	get empfaengerSelect() {
		return this.page.locator('#empfaenger');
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
		await this.empfaengerSelect.selectOption({ label: opts.empfaenger });
		await this.betreffInput.fill(opts.betreff);
		await this.editor.click();
		await this.editor.pressSequentially(opts.text);
		await this.sendButton.click();
	}

	rowByBetreff(betreff: string) {
		return this.page.locator('tr', { hasText: betreff });
	}
}
