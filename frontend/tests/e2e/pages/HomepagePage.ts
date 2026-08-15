import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für /verwaltung/homepage (Widget-Liste: Text-Block, Wettkampftage). */
export class HomepagePage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/verwaltung/homepage');
		// Warten bis der initiale Ladevorgang (Spinner) durch ist, bevor Widget-Karten
		// gezählt/angefasst werden — sonst racet ein sofortiges .count() gegen den Fetch.
		await this.addTypeSelect.waitFor({ state: 'visible' });
	}

	get widgetCards() {
		return this.page.locator('.card').filter({ has: this.page.locator('[id^="widget-toggle-"]') });
	}

	get addTypeSelect() {
		return this.page.locator('select');
	}

	get addButton() {
		return this.page.getByRole('button', { name: 'Hinzufügen' });
	}

	async addWidget(type: 'text_block' | 'naechste_wettkampftage') {
		await this.addTypeSelect.selectOption(type);
		await this.addButton.click();
	}

	/** Neu hinzugefügte Widgets sind automatisch im Bearbeiten-Modus offen — direkt die
	 * zuletzt hinzugefügte Karte (letztes Element) referenzieren. */
	get lastWidgetCard() {
		return this.widgetCards.last();
	}

	get saveButton() {
		return this.page.getByRole('button', { name: /\bSpeichern$/ });
	}

	deleteButtonForCard(card: ReturnType<HomepagePage['lastWidgetCard']>) {
		return card.locator('button[id^="widget-delete-"]');
	}
}
