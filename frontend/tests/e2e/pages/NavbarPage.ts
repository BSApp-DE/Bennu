import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für die globale Navbar (src/routes/+layout.svelte). */
export class NavbarPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	get toggler() {
		return this.page.locator('.navbar-toggler');
	}

	get ligenLink() {
		return this.page.getByRole('link', { name: /Ligaübersicht/ });
	}

	get vereineLink() {
		return this.page.getByRole('link', { name: /Vereine/ });
	}

	get verwaltungLink() {
		return this.page.getByRole('link', { name: 'Verwaltung' }).first();
	}

	get durchfuehrungLink() {
		return this.page.getByRole('link', { name: 'Durchführung' }).first();
	}

	/** Hilfe-Icon-Button ganz rechts in der Navbar, hinter dem Sprachwechsler. */
	get hilfeLink() {
		return this.page.getByRole('link', { name: 'Hilfe' });
	}

	/** Öffnet das Benutzer-Dropdown (Icon + Username-Button) in der Navbar. */
	async openUserMenu(username: string) {
		await this.page.getByRole('button', { name: new RegExp(username) }).click();
	}

	async logout(username: string) {
		await this.openUserMenu(username);
		await this.page.getByRole('button', { name: /Abmelden/ }).click();
	}

	/** Klappt die Navbar auf Mobilbreite auf (Bootstrap-Collapse-Toggle). */
	async expandMobileNav() {
		if (await this.toggler.isVisible()) {
			await this.toggler.click();
		}
	}
}
