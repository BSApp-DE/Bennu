import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für /verwaltung/vereine (Liste + Anlegen/Bearbeiten/Löschen, Logo). */
export class VereinePage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/verwaltung/vereine');
	}

	async gotoNeu() {
		await this.page.goto('/verwaltung/vereine/neu');
	}

	rowByName(name: string) {
		return this.page.locator('tr', { hasText: name });
	}

	/** DataTable ist standardmäßig paginiert (10 Zeilen/Seite) — vor dem Suchen einer
	 * Zeile per Name immer über das Suchfeld filtern, sonst kann die Zeile auf einer
	 * anderen Seite liegen und der Locator findet nichts. */
	async search(text: string) {
		await this.page.getByPlaceholder('Suchen…').fill(text);
	}

	async fillForm(opts: {
		name: string;
		identifierSuffix: string;
		region: string;
		website?: string;
		email?: string;
	}) {
		await this.page.locator('#name').fill(opts.name);
		await this.page.locator('#identifier').fill(opts.identifierSuffix);
		await this.page.locator('#region').selectOption({ label: opts.region });
		if (opts.website) await this.page.locator('#website').fill(opts.website);
		if (opts.email) await this.page.locator('#email').fill(opts.email);
	}

	get saveButton() {
		return this.page.getByRole('button', { name: /\bSpeichern$/ });
	}

	async deleteRow(name: string) {
		await this.search(name);
		const row = this.rowByName(name);
		await row
			.getByRole('button')
			.filter({ has: this.page.locator('.bi-trash') })
			.click();
		await this.page.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
	}

	async openByName(name: string) {
		await this.goto();
		await this.search(name);
		// Zeile kann zusätzlich einen Website-Link enthalten — gezielt den
		// Bearbeiten-Link (id="edit-verein-…") statt eines generischen Links treffen.
		const link = this.rowByName(name).locator('a[id^="edit-verein-"]');
		await link.click();
	}

	// ── Mannschaften (auf der Detailseite, nur bei bestehendem Verein) ───────
	// Wird u. a. für den DSGVO-Anonymisierungstest in mitglieder-verwaltung.spec.ts
	// gebraucht: ein Vereinsmitglied muss einer Mannschaft zugeordnet sein, damit
	// das Löschen serverseitig in eine Anonymisierung statt Löschung übergeht.

	get neueMannschaftButton() {
		return this.page.getByRole('button', { name: 'Neue Mannschaft' });
	}

	/** Ermittelt die ID der (einzigen) Pool-Mannschaft über den "Zur Mannschaft"-Link. */
	async ersteMannschaftId(): Promise<number> {
		const href = await this.page.locator('a[id^="zur-mannschaft-"]').first().getAttribute('href');
		const match = href?.match(/\/verwaltung\/mannschaften\/(\d+)/);
		if (!match) throw new Error('Mannschafts-Link nicht gefunden');
		return Number(match[1]);
	}

	// ── Druck (Mannschaft-scoped, Issue #4) ───────────────────────────────────
	// Nur sichtbar, wenn die (im Jahres-Selector aktive) Mannschaft einer Veranstaltung
	// zugeordnet ist (nicht Pool) — bei den seed_testdata-Vereinen für das aktuelle
	// Sportjahr der Fall (Testliga Recurve 2025). Erste passende Mannschaftszeile reicht.

	get dlLizenzenButton() {
		return this.page.locator('button[id^="dl-lizenzen-"]').first();
	}

	get dlRueckennummernButton() {
		return this.page.locator('button[id^="dl-rueckennummern-"]').first();
	}

	// ── Logo (nur bei bestehendem Verein) ────────────────────────────────────

	get logoUploadInput() {
		return this.page.locator('input[type="file"]');
	}

	get logoDeleteButton() {
		return this.page.getByRole('button', { name: /Logo entfernen/ });
	}

	get logoImg() {
		return this.page.locator('img.logo-img');
	}
}
