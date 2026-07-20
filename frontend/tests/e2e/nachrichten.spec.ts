import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { NachrichtenPage } from './pages/NachrichtenPage';
import { ADMIN_USERNAME } from './fixtures/test-data';

test.describe('Nachrichten', () => {
	test('Neue Nachricht senden und im Posteingang sehen', async ({ authedPage }) => {
		const nachrichten = new NachrichtenPage(authedPage);
		const betreff = `E2E Testnachricht ${Date.now()}`;

		await nachrichten.gotoNeu();
		await nachrichten.sendeNachricht({
			empfaenger: ADMIN_USERNAME,
			betreff,
			text: 'Dies ist eine automatisiert erzeugte E2E-Testnachricht.'
		});

		await expect(authedPage).toHaveURL(/\/nachrichten$/);
		await expect(nachrichten.rowByBetreff(betreff)).toBeVisible();
	});

	test('Mehrfachempfänger-Chips: hinzufügen, entfernen, erneut hinzufügen und senden', async ({
		authedPage
	}) => {
		const nachrichten = new NachrichtenPage(authedPage);
		const betreff = `E2E Mehrfachempfänger ${Date.now()}`;

		await nachrichten.gotoNeu();

		await nachrichten.addChip(ADMIN_USERNAME);
		await expect(nachrichten.chip(ADMIN_USERNAME)).toBeVisible();

		await nachrichten.removeChip(ADMIN_USERNAME);
		await expect(nachrichten.chip(ADMIN_USERNAME)).toHaveCount(0);

		await nachrichten.addChip(ADMIN_USERNAME);
		await expect(nachrichten.chip(ADMIN_USERNAME)).toBeVisible();

		await nachrichten.betreffInput.fill(betreff);
		await nachrichten.editor.click();
		await nachrichten.editor.pressSequentially('Mehrfachempfänger-Testinhalt.');
		await nachrichten.sendButton.click();

		await expect(authedPage).toHaveURL(/\/nachrichten$/);
		await expect(nachrichten.rowByBetreff(betreff)).toBeVisible();
	});
});
