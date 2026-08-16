import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für /verwaltung/mannschaften/[id] — hier nur der Ausschnitt, der für den
 * DSGVO-Anonymisierungstest in mitglieder-verwaltung.spec.ts gebraucht wird (Mitglied
 * zur Mannschaft hinzufügen, um eine PROTECT-FK-Referenz zu erzeugen). */
export class MannschaftPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto(mannschaftId: number) {
		await this.page.goto(`/verwaltung/mannschaften/${mannschaftId}`);
	}

	get mitgliedSelect() {
		return this.page.locator('select');
	}

	get addMitgliedButton() {
		return this.page.locator('#add-mitglied-btn');
	}

	async addMitgliedByName(vorname: string, nachname: string) {
		await this.mitgliedSelect.selectOption({ label: `${vorname} ${nachname}` });
		await this.addMitgliedButton.click();
	}
}
