import type { Page } from '@playwright/test';
import { expect } from '@playwright/test';
import { BasePage } from './BasePage';

/**
 * Page Object für /durchfuehrung (Übersicht) und /durchfuehrung/[tag_id]
 * (Startaufstellung, Spielplan erstellen, Navigation zum Schusszettel).
 */
export class DurchfuehrungPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async gotoUebersicht() {
		await this.page.goto('/durchfuehrung');
	}

	/** Öffnet die Durchführungsseite eines Wettkampftags über die Übersichtstabelle. */
	async openWettkampftag(veranstaltungName: string, tag: number) {
		const gruppe = this.page.locator('div.mb-4').filter({
			has: this.page.getByRole('heading', { level: 2, name: veranstaltungName, exact: true })
		});
		const row = gruppe.locator('tr', { hasText: `Tag ${tag}` });
		await row.getByRole('link', { name: 'Durchführung' }).click();
	}

	get startaufstellungSaveButton() {
		return this.page.getByRole('button', { name: 'Startaufstellung speichern' });
	}

	get spielplanCreateButton() {
		return this.page.getByRole('button', { name: 'Spielplan erstellen' });
	}

	get spielplanDeleteButton() {
		return this.page.getByRole('button', { name: 'Spielplan löschen' });
	}

	/**
	 * Löscht einen bereits vorhandenen Spielplan (samt Ergebnissen) für diesen
	 * Wettkampftag, falls einer existiert — macht den Test bei wiederholter
	 * lokaler Ausführung gegen eine bestehende Dev-DB idempotent.
	 */
	async ensureKeinSpielplan() {
		// Erst abwarten, bis die Seite fertig geladen hat (einer der beiden Buttons
		// sichtbar ist) — ein sofortiges isVisible() direkt nach der Navigation
		// träfe sonst auf den Ladezustand und würde fälschlich "false" liefern.
		await expect(this.spielplanCreateButton.or(this.spielplanDeleteButton)).toBeVisible();
		if (await this.spielplanDeleteButton.isVisible()) {
			await this.spielplanDeleteButton.click();
			// Scoped auf role=dialog (ConfirmModal) — sonst mehrdeutig mit dem
			// "Spielplan löschen"-Trigger-Button, dessen Name ebenfalls "löschen" enthält.
			await this.page.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
			await expect(this.spielplanCreateButton).toBeVisible();
		}
	}

	async createSpielplan() {
		await this.ensureKeinSpielplan();
		await this.spielplanCreateButton.click();
		await expect(this.spielplanDeleteButton).toBeVisible();
	}

	/** Öffnet den Schusszettel für die erste Begegnung im generierten Spielplan. */
	async openFirstSchusszettel() {
		await this.page
			.getByRole('link', { name: /Schusszettel/ })
			.first()
			.click();
	}
}
