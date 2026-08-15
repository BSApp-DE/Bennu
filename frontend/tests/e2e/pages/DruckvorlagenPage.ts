import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für /verwaltung/druckvorlagen (Liste + Editor). Die pdfme-Designer-Canvas
 * selbst (Drag&Drop/Feld-Platzierung) wird bewusst als Black Box behandelt — kein
 * Standard-DOM, zu brittle für Playwright (siehe Analyse zu Issue #4). */
export class DruckvorlagenPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/verwaltung/druckvorlagen');
	}

	async gotoNeu() {
		await this.page.goto('/verwaltung/druckvorlagen/neu');
	}

	get typFilterSelect() {
		return this.page.locator('#filter-dokument-typ');
	}

	rowByName(name: string) {
		return this.page.locator('tr', { hasText: name });
	}

	// ── Editor ───────────────────────────────────────────────────────────────

	get nameInput() {
		return this.page.locator('#druckvorlage-name');
	}

	get typSelect() {
		return this.page.locator('#druckvorlage-typ');
	}

	get sichtbarkeitSelect() {
		return this.page.locator('#druckvorlage-sichtbarkeit');
	}

	/** "Speichern"-Button lebt im PdfDesigner-Toolbar (nicht im Formular selbst). */
	get designerSaveButton() {
		return this.page.getByRole('button', { name: 'Speichern' });
	}

	get platzhalterButton() {
		return this.page.getByRole('button', { name: 'Platzhalter' });
	}

	get platzhalterModal() {
		return this.page.getByRole('dialog').filter({ hasText: 'Verfügbare Platzhalter' });
	}

	get duplizierenButtonEditor() {
		return this.page.getByRole('button', { name: 'Duplizieren' });
	}

	// ── Liste ────────────────────────────────────────────────────────────────

	async duplizieren(name: string) {
		await this.rowByName(name).locator('button[id^="duplizieren-druckvorlage-"]').click();
	}

	async openEdit(name: string) {
		await this.rowByName(name).locator('a[id^="edit-druckvorlage-"]').click();
	}

	async deleteRow(name: string) {
		await this.rowByName(name).locator('button[id^="delete-druckvorlage-"]').click();
		await this.page.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
	}
}
