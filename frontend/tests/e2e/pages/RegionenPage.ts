import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für /verwaltung/regionen (Karten-Grid statt DataTable). */
export class RegionenPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	/**
	 * Navigiert NICHT per hartem `page.goto('/verwaltung/regionen')` — die Seite lädt die
	 * Regionsliste in `onMount` ohne Guard auf `auth.initialized` (anders als vereine/
	 * mitglieder/ligen), wodurch bei einer harten Navigation der Request regelmäßig vor dem
	 * Access-Token feuert und mit 401 fehlschlägt (Liste bleibt dauerhaft leer, kein Retry).
	 * Stattdessen über `/verwaltung` + Klick auf die Regionen-Kachel navigieren, wie ein
	 * echter Nutzer es via Navbar täte — dort ist `auth` zu diesem Zeitpunkt bereits
	 * initialisiert.
	 */
	async goto() {
		await this.page.goto('/verwaltung');
		await this.page.locator('a[href="/verwaltung/regionen"]').click();
		await this.page.waitForURL(/\/verwaltung\/regionen$/);
	}

	card(name: string) {
		return this.page.locator('.card', { hasText: name });
	}

	get createButton() {
		return this.page.getByRole('button', { name: 'Neue Region' });
	}

	async fillModalForm(opts: { name: string; kuerzel: string; typ: string }) {
		await this.page.locator('#region-name').fill(opts.name);
		await this.page.locator('#region-kuerzel').fill(opts.kuerzel);
		await this.page.locator('#region-typ').fill(opts.typ);
	}

	get modalSaveButton() {
		return this.page.getByRole('dialog').getByRole('button', { name: /\bSpeichern$/ });
	}

	async openEdit(name: string) {
		await this.card(name).locator('button[id^="edit-region-"]').click();
	}

	async deleteRegion(name: string) {
		await this.card(name).locator('button[id^="delete-region-"]').click();
		await this.page.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
	}

	logoUploadInput(name: string) {
		return this.card(name).locator('input[type="file"]');
	}

	logoDeleteButton(name: string) {
		return this.card(name).getByRole('button', { name: /Logo entfernen/ });
	}

	logoImg(name: string) {
		return this.card(name).locator('img.region-logo');
	}
}
