import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für /verwaltung/mitglieder (Liste + Anlegen/Bearbeiten/Löschen). */
export class MitgliederPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/verwaltung/mitglieder');
	}

	async gotoNeu() {
		await this.page.goto('/verwaltung/mitglieder/neu');
	}

	// Nachname/Vorname sind getrennte DataTable-Spalten ohne Whitespace-Textknoten
	// dazwischen im DOM (Svelte trimmt insignifikantes Whitespace zwischen Tags) — ein
	// zusammengesetzter "Vorname Nachname"-String matcht daher NIE per hasText-Substring.
	// Zeilen stattdessen eindeutig über den (Test-)Vornamen identifizieren.
	rowByVorname(vorname: string) {
		return this.page.locator('tr', { hasText: vorname });
	}

	/** DataTable ist standardmäßig paginiert — vor Zeilen-Lookups über das Suchfeld filtern. */
	async search(text: string) {
		await this.page.getByPlaceholder('Suchen…').fill(text);
	}

	async fillForm(opts: {
		vorname: string;
		nachname: string;
		geburtsjahr: number;
		mitgliedsnummerSuffix: string;
		verein: string;
		beitrittsdatum: string;
	}) {
		await this.page.locator('#vorname').fill(opts.vorname);
		await this.page.locator('#nachname').fill(opts.nachname);
		await this.page.locator('#geburtsjahr').fill(String(opts.geburtsjahr));
		await this.page.locator('#mitgliedsnummer').fill(opts.mitgliedsnummerSuffix);
		await this.page.locator('#verein').selectOption({ label: opts.verein });
		await this.page.locator('#beitrittsdatum').fill(opts.beitrittsdatum);
	}

	get saveButton() {
		return this.page.getByRole('button', { name: /\bSpeichern$/ });
	}

	async deleteRow(vorname: string) {
		await this.search(vorname);
		const row = this.rowByVorname(vorname);
		await row
			.getByRole('button')
			.filter({ has: this.page.locator('.bi-trash') })
			.click();
		await this.page.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
	}

	async openByVorname(vorname: string) {
		await this.goto();
		await this.search(vorname);
		await this.rowByVorname(vorname).locator('a[id^="edit-mitglied-"]').click();
	}

	/** DSGVO-anonymisierte Mitglieder sind standardmäßig ausgeblendet (Issue #23) —
	 * vor dem Suchen nach einem anonymisierten Mitglied aktivieren. */
	async showAnonymisierteEinblenden() {
		await this.page.locator('#show-anonymisierte').check();
	}
}
