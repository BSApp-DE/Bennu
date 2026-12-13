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
	 * Öffnet eine Liga über die Suche. Auf Desktop würde ein Klick auf die Zeile die Liga nur im
	 * Detailpanel anzeigen (Split-View, Issue #218); der Link „Details" der Zeile öffnet dagegen
	 * immer die eigenständige Detailseite `/ligen/{id}` (Seiten-Überschrift h1).
	 */
	async openLigaViaSuche(name: string) {
		await this.searchInput.fill(name);
		await this.page
			.getByRole('link', { name: new RegExp(`Details: .*${escapeRegExp(name)}`) })
			.first()
			.click();
	}

	async openTab(tab: 'Überblick' | 'Tabelle' | 'Turnierbaum' | 'Ergebnisse' | 'Statistiken') {
		await this.page.getByRole('button', { name: new RegExp(tab) }).click();
	}

	/** Klickt die erste Match-Karte der Ergebnisse (Details-Pfeil) → Match-Detailseite. */
	async openFirstErgebnisZeile() {
		const link = this.page.locator('tbody.match-group').first().locator('a.go-link');
		await expect(link).toBeVisible();
		await link.click();
	}

	get matchDetailHeading() {
		return this.page.getByRole('heading', { name: /^Match \d+ – Begegnung \d+$/ });
	}
}

function escapeRegExp(value: string): string {
	return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}
