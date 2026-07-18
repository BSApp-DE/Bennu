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
});
