import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für /verwaltung/benutzer (Tabs: Benutzer, Rollen). */
export class BenutzerPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	async goto() {
		await this.page.goto('/verwaltung/benutzer');
	}

	async gotoRollenTab() {
		await this.page.getByRole('link', { name: /Rollen/ }).click();
	}

	async gotoBenutzerTab() {
		await this.page.getByRole('link', { name: /Benutzer/ }).click();
	}

	async search(text: string) {
		await this.page.getByPlaceholder('Suchen…').fill(text);
	}

	rowByText(text: string) {
		return this.page.locator('tr', { hasText: text });
	}

	// ── Benutzer ─────────────────────────────────────────────────────────────

	get newUserButton() {
		return this.page.getByRole('button', { name: 'Neuer Benutzer' });
	}

	async fillCreateUserForm(opts: { username: string; email?: string; password: string }) {
		await this.page.locator('#new-username').fill(opts.username);
		if (opts.email) await this.page.locator('#new-email').fill(opts.email);
		await this.page.locator('#new-password').fill(opts.password);
	}

	get createUserSubmitButton() {
		return this.page.getByRole('button', { name: 'Benutzer anlegen' });
	}

	async openEditUser(username: string) {
		await this.rowByText(username)
			.getByRole('button', { name: 'Bearbeiten' })
			.click();
	}

	get editActiveSwitch() {
		return this.page.locator('#edit-active');
	}

	get editStaffSwitch() {
		return this.page.locator('#edit-staff');
	}

	get saveUserButton() {
		return this.page.getByRole('dialog').getByRole('button', { name: /\bSpeichern$/ });
	}

	async deleteUser(username: string) {
		await this.rowByText(username).locator('button[id^="delete-user-"]').click();
		await this.page.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
	}

	// ── Rollen ───────────────────────────────────────────────────────────────

	get newRoleButton() {
		return this.page.getByRole('button', { name: 'Neue Rolle' });
	}

	get roleNameInput() {
		return this.page.locator('#role-name');
	}

	/** Erste verfügbare Berechtigungs-Checkbox — Details egal, Test prüft nur, dass sich
	 * eine Zuweisung speichern/laden lässt, nicht welche konkrete Permission. */
	get firstPermissionCheckbox() {
		return this.page.locator('input[id^="perm-"]').first();
	}

	get saveRoleButton() {
		return this.page.getByRole('dialog').getByRole('button', { name: /\bSpeichern$/ });
	}

	async openEditRole(roleName: string) {
		await this.rowByText(roleName)
			.getByRole('button', { name: 'Bearbeiten' })
			.click();
	}

	async deleteRole(roleName: string) {
		await this.rowByText(roleName).locator('button[id^="delete-role-"]').click();
		await this.page.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
	}
}
