import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/**
 * Page Object für den öffentlichen Vereins-Bereich: Vereine-Hub (`/vereine`, Region→Verein-
 * Wizard) + Vereins-Profilseite (`/vereine/[id]`, Tabs Vereinsinfo/Schützen/Tabellenverlauf).
 * Nicht zu verwechseln mit `VereinePage` (Admin-CRUD unter `/verwaltung/vereine`).
 */
export class PublicVereinePage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/vereine');
	}

	get regionSearchInput() {
		return this.page.getByPlaceholder('Region suchen …');
	}

	/** Öffnet ein Vereinsprofil direkt über die Hub-Suche (Freitext matcht auch Vereine,
	 * nicht nur Regionen — siehe searchResultVereine in vereine/+page.svelte). Die
	 * Ergebniskarte ist ein `<button>`, dessen Accessible Name Vereinsname + Region-Badge
	 * zusammen enthält — kein exact:true, sonst kein Treffer. */
	async openVereinViaSuche(name: string) {
		await this.regionSearchInput.fill(name);
		await this.page.getByRole('button', { name }).first().click();
	}

	// KEIN exact:true — Icon und i18n-Text stehen im Template auf getrennten Zeilen,
	// Svelte kompiliert das zu einem führenden Leerzeichen-Textknoten (siehe CLAUDE.md,
	// E2E-Testing-Konventionen: exact:true matcht dann nie, wirkt wie ein Hänger).
	async openTab(tab: 'Vereinsinfo' | 'Schützen' | 'Tabellenverlauf') {
		await this.page.getByRole('button', { name: tab }).click();
	}

	rowByMannschaftLiga(ligaName: string) {
		return this.page.locator('tbody tr', { hasText: ligaName });
	}

	linkToSchuetze(name: string) {
		return this.page.getByRole('link', { name });
	}
}
