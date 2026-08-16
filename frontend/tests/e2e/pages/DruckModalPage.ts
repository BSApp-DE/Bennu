import type { Download, Page } from '@playwright/test';
import { expect } from '@playwright/test';
import { BasePage } from './BasePage';

/**
 * Page Object für die DruckModal-Komponente (`src/lib/components/DruckModal.svelte`) —
 * scope-unabhängig, wird von mehreren Seiten aus geöffnet (Durchführung, Vereine,
 * Veranstaltungen). Deckt nur die Interaktion NACH dem Öffnen ab (Modal ist bereits offen,
 * öffnende Buttons unterscheiden sich je Seite und leben in den jeweiligen Page Objects).
 */
export class DruckModalPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	get modal() {
		return this.page.getByRole('dialog').filter({ hasText: 'PDF-Vorschau' });
	}

	get herunterladenButton() {
		return this.modal.getByRole('button', { name: 'Herunterladen' });
	}

	get zurueckButton() {
		return this.modal.getByRole('button', { name: 'Zurück zur Übersicht' });
	}

	get preview() {
		return this.modal.locator('iframe');
	}

	/** Wartet bis die PDF-Generierung (Web-Worker oder synchroner Fallback) fertig ist —
	 * "Herunterladen" ist erst enabled, wenn `pdfBytes` gesetzt wurde. Bei vielen Seiten
	 * (z. B. Schusszettel, bis zu 28) kann das im Web-Worker spürbar länger dauern. */
	async waitUntilReady(timeout = 30000) {
		await expect(this.herunterladenButton).toBeEnabled({ timeout });
		await expect(this.preview).toBeVisible();
	}

	/** Klickt "Herunterladen" und fängt den ausgelösten Browser-Download ab. */
	async download(): Promise<Download> {
		const downloadPromise = this.page.waitForEvent('download');
		await this.herunterladenButton.click();
		return downloadPromise;
	}

	async close() {
		await this.zurueckButton.click();
	}
}
