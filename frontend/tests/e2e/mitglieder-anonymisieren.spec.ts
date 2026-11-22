import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { MitgliederPage } from './pages/MitgliederPage';
import { VereinePage } from './pages/VereinePage';
import { MannschaftPage } from './pages/MannschaftPage';

// Zweistufige DSGVO-Löschung von Vereinsmitgliedern (Issue #92/#94):
// Schritt 1 = Löschen eines eingesetzten Mitglieds anonymisiert die Personendaten (Name bleibt),
// Schritt 2 = „Vollständig anonymisieren“ überschreibt zusätzlich Vor- und Nachname.
// Wie im bestehenden Anonymisierungstest (mitglieder-verwaltung.spec.ts) bleiben Verein, Mannschaft
// und Mitglied wegen der PROTECT-FK dauerhaft in der DB → eindeutiger Suffix pro Testlauf.
const SUFFIX = `${Date.now().toString().slice(-6)}`;

test.describe('Mitglied vollständig anonymisieren (Issue #94)', () => {
	test('Schritt 1 → Schritt 2: Name wird zum Platzhalter, Bearbeitung gesperrt, Button verschwindet', async ({
		authedPage
	}) => {
		const mitglieder = new MitgliederPage(authedPage);
		const vereine = new VereinePage(authedPage);
		const mannschaft = new MannschaftPage(authedPage);

		const vereinName = `E2E Anon Verein ${SUFFIX}`;
		const vorname = `E2EAnon${SUFFIX}`;
		const nachname = 'Vollstaendig';

		// ── Verein, Pool-Mannschaft und eingesetztes Mitglied anlegen ───────
		await vereine.gotoNeu();
		await vereine.fillForm({
			name: vereinName,
			identifierSuffix: `ANON${SUFFIX}`,
			region: 'Testregion'
		});
		await vereine.saveButton.click();
		await expect(authedPage).toHaveURL(/\/verwaltung\/vereine$/);
		await vereine.openByName(vereinName);
		await vereine.neueMannschaftButton.click();
		const mannschaftId = await vereine.ersteMannschaftId();

		await mitglieder.gotoNeu();
		await mitglieder.fillForm({
			vorname,
			nachname,
			geburtsjahr: 1990,
			mitgliedsnummerSuffix: `ANON${SUFFIX}`,
			verein: vereinName,
			beitrittsdatum: '2020-01-01'
		});
		await mitglieder.saveButton.click();
		await expect(authedPage).toHaveURL(/\/verwaltung\/mitglieder$/);

		await mannschaft.goto(mannschaftId);
		await mannschaft.addMitgliedByName(vorname, nachname);
		await expect(authedPage.locator('table')).toContainText(vorname);

		// ── Schritt 1: Löschen anonymisiert die Personendaten, der Name bleibt ──
		await mitglieder.goto();
		await mitglieder.search(vorname);
		await mitglieder.deleteRow(vorname);
		await mitglieder.expectToast(/anonymisiert/);

		// Standardmäßig ausgeblendet; über den Schalter einblenden und öffnen
		await mitglieder.showAnonymisierteEinblenden();
		await mitglieder.search(vorname);
		await mitglieder.rowByVorname(vorname).locator('a[id^="edit-mitglied-"]').click();

		await expect(authedPage.locator('#hinweis-dsgvo-geloescht')).toBeVisible();
		await expect(authedPage.locator('#vorname')).toBeDisabled();
		await expect(authedPage.locator('#vorname')).toHaveValue(vorname);
		await expect(authedPage.locator('#anonymisieren-mitglied')).toBeVisible();

		// ── Schritt 2: Bestätigung abbrechen ändert nichts ──────────────────
		await authedPage.locator('#anonymisieren-mitglied').click();
		const dialog = authedPage.getByRole('dialog');
		await expect(dialog).toContainText('unwiderruflich');
		await expect(dialog).toContainText(`${vorname} ${nachname}`);
		await dialog.getByRole('button', { name: /Abbrechen/ }).click();
		await expect(dialog).toBeHidden();
		await expect(authedPage.locator('#vorname')).toHaveValue(vorname);

		// ── Schritt 2: bestätigen ───────────────────────────────────────────
		await authedPage.locator('#anonymisieren-mitglied').click();
		await authedPage
			.getByRole('dialog')
			.getByRole('button', { name: /Endgültig anonymisieren/ })
			.click();
		// Spezifisch: der Hinweis-Alert auf der Seite hat ebenfalls role="alert"
		await mitglieder.expectToast(/Das Mitglied wurde vollständig anonymisiert/);

		await expect(authedPage.locator('#hinweis-vollstaendig-anonymisiert')).toBeVisible();
		await expect(authedPage.locator('#vorname')).toHaveValue('Anonym');
		await expect(authedPage.locator('#nachname')).toHaveValue('[DSGVO-gelöscht]');
		await expect(authedPage.locator('#anonymisieren-mitglied')).toHaveCount(0);

		// ── Der Platzhalter erscheint auch in der öffentlichen Mannschaftsansicht ──
		const res = await authedPage.request.get(`/api/public/mannschaften/${mannschaftId}`);
		expect(res.ok()).toBeTruthy();
		const namen = (await res.json()).members.map(
			(m: { first_name: string; last_name: string }) => `${m.first_name} ${m.last_name}`
		);
		expect(namen).toContain('Anonym [DSGVO-gelöscht]');
		expect(namen).not.toContain(`${vorname} ${nachname}`);
	});
});
