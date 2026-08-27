import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { MitgliederPage } from './pages/MitgliederPage';
import { VereinePage } from './pages/VereinePage';
import { MannschaftPage } from './pages/MannschaftPage';
import { VEREIN_NAMEN } from './fixtures/test-data';

const SUFFIX = Date.now().toString().slice(-6);

test.describe('Mitglieder (Verwaltung CRUD)', () => {
	test('Mitglied anlegen, bearbeiten und löschen', async ({ authedPage }) => {
		const mitglieder = new MitgliederPage(authedPage);
		const vorname = `E2ETest${SUFFIX}`;
		const nachname = 'Nachname';
		const nachnameBearbeitet = `${nachname} (bearbeitet)`;

		// Aufräumen von evtl. fehlgeschlagenen Vorläufen (Vorname allein reicht als
		// eindeutiger Suchbegriff/Zeilen-Identifikator, siehe MitgliederPage.rowByVorname).
		await mitglieder.goto();
		await mitglieder.search(vorname);
		if (await mitglieder.rowByVorname(vorname).isVisible()) {
			await mitglieder.deleteRow(vorname);
		}

		// ── Anlegen ──────────────────────────────────────────────────────────
		await mitglieder.gotoNeu();
		await mitglieder.fillForm({
			vorname,
			nachname,
			geburtsdatum: '1990-01-01',
			mitgliedsnummerSuffix: `E2E${SUFFIX}`,
			verein: VEREIN_NAMEN[0],
			beitrittsdatum: '2020-01-01'
		});
		await mitglieder.saveButton.click();

		await expect(authedPage).toHaveURL(/\/verwaltung\/mitglieder$/);
		await mitglieder.search(vorname);
		await expect(mitglieder.rowByVorname(vorname)).toBeVisible();
		await expect(mitglieder.rowByVorname(vorname)).toContainText(nachname);

		// ── Bearbeiten ───────────────────────────────────────────────────────
		await mitglieder.openByVorname(vorname);
		await expect(authedPage.locator('#nachname')).toHaveValue(nachname);
		await authedPage.locator('#nachname').fill(nachnameBearbeitet);
		await mitglieder.saveButton.click();
		await expect(authedPage).toHaveURL(/\/verwaltung\/mitglieder$/);
		await mitglieder.search(vorname);
		await expect(mitglieder.rowByVorname(vorname)).toContainText(nachnameBearbeitet);

		// ── Löschen ──────────────────────────────────────────────────────────
		await mitglieder.deleteRow(vorname);
		await expect(mitglieder.rowByVorname(vorname)).toHaveCount(0);
	});

	// DSGVO-Anonymisierung (Issue #3, siehe FACHLICHKEIT/CLAUDE.md „DSGVO-Anonymisierung"):
	// Ist ein Mitglied per PROTECT-FK in einer Mannschaft eingesetzt, weigert sich das Backend
	// zu löschen und anonymisiert stattdessen die Personendaten (Name bleibt für Ergebnislisten
	// erhalten, siehe vereinsverwaltung/api.py delete_mitglied). Aufbau dafür: eigener Verein +
	// eigene Pool-Mannschaft + eigenes Mitglied, das der Mannschaft zugeordnet wird — danach
	// bleiben Verein/Mannschaft/anonymisiertes Mitglied dauerhaft in der DB (PROTECT verhindert
	// auch das Aufräumen), daher eindeutiger Suffix pro Testlauf statt Cleanup.
	test('Mitglied in Mannschaft eingesetzt → Löschen anonymisiert statt entfernt', async ({
		authedPage
	}) => {
		const mitglieder = new MitgliederPage(authedPage);
		const vereine = new VereinePage(authedPage);
		const mannschaft = new MannschaftPage(authedPage);

		const vereinName = `E2E DSGVO Verein ${SUFFIX}`;
		const vorname = `E2EDsgvo${SUFFIX}`;
		const nachname = 'Schuetze';

		// ── Verein + Pool-Mannschaft anlegen ────────────────────────────────
		await vereine.gotoNeu();
		await vereine.fillForm({
			name: vereinName,
			identifierSuffix: `DSGVO${SUFFIX}`,
			region: 'Testregion'
		});
		await vereine.saveButton.click();
		await expect(authedPage).toHaveURL(/\/verwaltung\/vereine$/);

		await vereine.openByName(vereinName);
		await vereine.neueMannschaftButton.click();
		const mannschaftId = await vereine.ersteMannschaftId();

		// ── Mitglied anlegen ─────────────────────────────────────────────────
		await mitglieder.gotoNeu();
		await mitglieder.fillForm({
			vorname,
			nachname,
			geburtsdatum: '1990-01-01',
			mitgliedsnummerSuffix: `DSGVO${SUFFIX}`,
			verein: vereinName,
			beitrittsdatum: '2020-01-01'
		});
		await mitglieder.saveButton.click();
		await expect(authedPage).toHaveURL(/\/verwaltung\/mitglieder$/);

		// ── Mitglied der Mannschaft zuordnen (PROTECT-FK) ───────────────────
		await mannschaft.goto(mannschaftId);
		await mannschaft.addMitgliedByName(vorname, nachname);
		await expect(authedPage.locator('table')).toContainText(vorname);

		// ── Löschen → Anonymisierung statt Entfernung ───────────────────────
		await mitglieder.goto();
		await mitglieder.search(vorname);
		await mitglieder.deleteRow(vorname);
		await mitglieder.expectToast(/anonymisiert/);
		// Name bleibt erhalten (siehe Backend-Kommentar „Name bleibt für Ergebnislisten
		// erhalten") — Zeile ist weiterhin vorhanden, nur Mitgliedsnummer/Geburtsdatum/
		// Nationalität wurden serverseitig zurückgesetzt. Anonymisierte Mitglieder sind
		// standardmäßig ausgeblendet (Issue #23) — Schieberegler vor der Sichtbarkeits-
		// prüfung aktivieren.
		await mitglieder.showAnonymisierteEinblenden();
		await mitglieder.search(vorname);
		await expect(mitglieder.rowByVorname(vorname)).toBeVisible();
	});
});
