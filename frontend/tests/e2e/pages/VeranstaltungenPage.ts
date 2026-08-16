import type { Page } from '@playwright/test';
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

	/** Öffnet die Detailseite über den Link in der Liste (statt direkter goto-URL, damit die ID egal ist). */
	async openByName(name: string) {
		await this.goto();
		await this.rowByName(name).getByRole('link').click();
	}

	// ── Mannschaftsverwaltung auf der Detailseite (Issue #2) ─────────────────

	rowByVereinName(verein: string) {
		return this.page.locator('table tbody tr', { hasText: verein });
	}

	get addPlatzhalterButton() {
		return this.page.getByRole('button', { name: 'Platzhalter' });
	}

	get togglePoolSelectButton() {
		return this.page.getByRole('button', { name: 'Aus Pool einschreiben' });
	}

	get poolSelect() {
		return this.page.locator('#pool-select');
	}

	get poolAssignConfirmButton() {
		return this.page.locator('#pool-select-confirm');
	}

	nummerInput(verein: string) {
		return this.rowByVereinName(verein).locator('input[type="number"]');
	}

	nummerEditButton(mannschaftId: number) {
		return this.page.locator(`#nummer-edit-${mannschaftId}`);
	}

	nummerSaveButton(mannschaftId: number) {
		return this.page.locator(`#nummer-save-${mannschaftId}`);
	}

	abmeldenButton(mannschaftId: number) {
		return this.page.locator(`#abmelden-${mannschaftId}`);
	}

	async mannschaftIdFromRow(verein: string): Promise<number> {
		const editButton = this.rowByVereinName(verein).locator('[id^="nummer-edit-"]');
		const id = await editButton.getAttribute('id');
		return Number(id?.replace('nummer-edit-', ''));
	}

	get vorjahrButton() {
		return this.page.getByRole('button', { name: 'Aus Vorjahr übernehmen' });
	}

	get vorjahrUebernehmenButton() {
		return this.page.getByRole('dialog').getByRole('button', { name: 'Übernehmen' });
	}

	// ── Abrechnung (Startgeld-Druck, Issue #4) ────────────────────────────────

	get abrechnungDruckenButton() {
		return this.page.getByRole('button', { name: 'Abrechnung drucken' });
	}
}
