import type { Page } from '@playwright/test';
import { expect } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für den öffentlichen Lesepfad: Ligen-Liste → Liga-Hub → Match-Detail. */
export class LigenPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/ligen');
	}

	get searchInput() {
		return this.page.getByPlaceholder('Liga oder Region suchen …');
	}

	/**
	 * Öffnet eine Liga direkt über die Suche (statt über die kaskadierenden
	 * Karten) — Ligen mit Unterligen brauchen dort einen zweiten Klick zum
	 * Aufklappen, die Suchergebnis-Karte navigiert dagegen immer direkt.
	 */
	async openLigaViaSuche(name: string) {
		await this.searchInput.fill(name);
		await this.page.getByRole('button', { name }).first().click();
	}

	async openTab(tab: 'Überblick' | 'Tabelle' | 'Turnierbaum' | 'Ergebnisse' | 'Statistiken') {
		await this.page.getByRole('button', { name: new RegExp(tab) }).click();
	}

	/** Klickt die erste Zeile der Ergebnistabelle → navigiert zur Match-Detailseite. */
	async openFirstErgebnisZeile() {
		const row = this.page.locator('tr.match-row').first();
		await expect(row).toBeVisible();
		await row.click();
	}

	get matchDetailHeading() {
		return this.page.getByRole('heading', { name: /^Match \d+ – Begegnung \d+$/ });
	}
}
