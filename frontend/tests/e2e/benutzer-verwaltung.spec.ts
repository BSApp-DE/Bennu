import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { BenutzerPage } from './pages/BenutzerPage';

const SUFFIX = Date.now().toString().slice(-6);

test.describe('Benutzerverwaltung', () => {
	test('Benutzer anlegen, bearbeiten und löschen', async ({ authedPage }) => {
		const benutzer = new BenutzerPage(authedPage);
		const username = `e2e_test_user_${SUFFIX}`;

		await benutzer.goto();
		await benutzer.search(username);
		if (await benutzer.rowByText(username).isVisible()) {
			await benutzer.deleteUser(username);
		}

		// ── Anlegen ──────────────────────────────────────────────────────────
		await benutzer.newUserButton.click();
		await benutzer.fillCreateUserForm({
			username,
			email: `${username}@example.test`,
			password: 'E2E-Test-Passwort-1'
		});
		await benutzer.createUserSubmitButton.click();
		await benutzer.expectToast(/wurde angelegt/);

		await benutzer.search(username);
		await expect(benutzer.rowByText(username)).toBeVisible();

		// ── Bearbeiten (Staff-Flag umschalten) ──────────────────────────────
		await benutzer.openEditUser(username);
		await expect(benutzer.editStaffSwitch).not.toBeChecked();
		await benutzer.editStaffSwitch.check();
		await benutzer.saveUserButton.click();
		await benutzer.expectToast(/gespeichert/);
		await benutzer.search(username);
		// Staff-Icon (shield-fill-check) erscheint in der Staff-Spalte, sobald gesetzt.
		await expect(benutzer.rowByText(username).locator('.bi-shield-fill-check')).toBeVisible();

		// ── Löschen ──────────────────────────────────────────────────────────
		await benutzer.deleteUser(username);
		await expect(benutzer.rowByText(username)).toHaveCount(0);
	});

	test('Rolle anlegen, bearbeiten und löschen', async ({ authedPage }) => {
		const benutzer = new BenutzerPage(authedPage);
		const roleName = `E2E Testrolle ${SUFFIX}`;
		const roleNameBearbeitet = `${roleName} bearbeitet`;

		await benutzer.goto();
		await benutzer.gotoRollenTab();
		for (const name of [roleName, roleNameBearbeitet]) {
			await benutzer.search(name);
			if (await benutzer.rowByText(name).isVisible()) {
				await benutzer.deleteRole(name);
			}
		}

		// ── Anlegen (mit einer Berechtigung) ────────────────────────────────
		await benutzer.newRoleButton.click();
		await benutzer.roleNameInput.fill(roleName);
		await benutzer.firstPermissionCheckbox.check();
		await benutzer.saveRoleButton.click();
		await benutzer.expectToast(/gespeichert/);

		await benutzer.search(roleName);
		await expect(benutzer.rowByText(roleName)).toBeVisible();

		// Neu navigieren statt im selben DOM-Zustand weiterzuarbeiten: nach dem Schließen des
		// Anlegen-Modals blieb im manuellen Test wiederholt ein Bootstrap-Modal-Backdrop mit
		// aktiven pointer-events hängen und blockierte jeden weiteren Klick (gleiches Muster
		// wie bei /verwaltung/regionen, siehe Issue #18) — Reload räumt das zuverlässig auf.
		await benutzer.goto();
		await benutzer.gotoRollenTab();
		await benutzer.search(roleName);

		// ── Bearbeiten (umbenennen) ──────────────────────────────────────────
		await benutzer.openEditRole(roleName);
		await expect(benutzer.roleNameInput).toHaveValue(roleName);
		await benutzer.roleNameInput.fill(roleNameBearbeitet);
		await benutzer.saveRoleButton.click();
		await benutzer.expectToast(/gespeichert/);
		await benutzer.search(roleNameBearbeitet);
		await expect(benutzer.rowByText(roleNameBearbeitet)).toBeVisible();

		// ── Löschen ──────────────────────────────────────────────────────────
		await benutzer.deleteRole(roleNameBearbeitet);
		await expect(benutzer.rowByText(roleNameBearbeitet)).toHaveCount(0);
	});
});
