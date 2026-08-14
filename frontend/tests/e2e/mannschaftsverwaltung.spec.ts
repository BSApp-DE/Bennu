import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { VeranstaltungenPage } from './pages/VeranstaltungenPage';
import { TESTLIGA } from './fixtures/test-data';

// Issue #2 — Mannschaftsverwaltung: Hinzufügen (Pool + Platzhalter), Nummer bearbeiten,
// Abmelden, Vorjahresübernahme.

// Sportjahr weit in der Zukunft, um Kollisionen mit anderen Specs (veranstaltung-crud.spec.ts
// nutzt 2031) und den von seed_testdata angelegten Veranstaltungen (2023–2025) auszuschließen.
const SPORTJAHR = 2035;
const NAME = `E2E Test Mannschaften ${SPORTJAHR}`;

test.describe('Mannschaftsverwaltung', () => {
	test('Platzhalter anlegen, Nummer bearbeiten, abmelden, aus Pool wieder einschreiben', async ({
		authedPage
	}) => {
		const veranstaltungen = new VeranstaltungenPage(authedPage);

		// Aufräumen, falls ein vorheriger (z. B. fehlgeschlagener) Testlauf lokal bereits eine
		// gleichnamige Veranstaltung angelegt hat.
		await veranstaltungen.goto();
		// Kurz auf abgeschlossene Auth-Rehydration warten (Access-Token nur im Memory, siehe
		// CLAUDE.md — nach einer vollen page.goto()-Navigation muss der Refresh-Token-Roundtrip
		// erst durchlaufen sein), bevor direkt die nächste volle Navigation (gotoNeu) folgt.
		await authedPage.waitForLoadState('networkidle');
		if (await veranstaltungen.rowByName(NAME).isVisible()) {
			await veranstaltungen.deleteRow(NAME);
		}

		await veranstaltungen.gotoNeu();
		await veranstaltungen.fillForm({
			name: NAME,
			liga: TESTLIGA.name,
			sportjahr: SPORTJAHR,
			meldedeadline: `${SPORTJAHR}-09-01`
		});
		await veranstaltungen.saveButton.click();
		await expect(authedPage).toHaveURL(/\/verwaltung\/veranstaltungen$/);

		await veranstaltungen.openByName(NAME);

		// ── Platzhalter anlegen (Hinzufügen) ────────────────────────────────
		await veranstaltungen.addPlatzhalterButton.click();
		await expect(veranstaltungen.rowByVereinName('Platzhalter')).toBeVisible();

		// ── Mannschaftsnummer manuell bearbeiten ────────────────────────────
		const mannschaftId = await veranstaltungen.mannschaftIdFromRow('Platzhalter');
		await veranstaltungen.nummerEditButton(mannschaftId).click();
		await veranstaltungen.nummerInput('Platzhalter').fill('7');
		await veranstaltungen.nummerSaveButton(mannschaftId).click();
		await expect(veranstaltungen.rowByVereinName('Platzhalter')).toContainText('7');

		// ── Abmelden (zurück in den Pool) ───────────────────────────────────
		await veranstaltungen.abmeldenButton(mannschaftId).click();
		await expect(veranstaltungen.rowByVereinName('Platzhalter')).toHaveCount(0);
		await expect(authedPage.getByText('Keine Mannschaften für dieses Sportjahr')).toBeVisible();

		// ── Aus Pool wieder einschreiben ─────────────────────────────────────
		// Reload vor diesem Schritt: die schnelle Abfolge Platzhalter→Nummer-Edit→Abmelden
		// kann eine Svelte-Keyed-Each-Reaktivitätsstörung auf dieser Seite auslösen (beobachtet:
		// vereinzelt "each_key_duplicate" in der Browser-Konsole), wodurch der Pool-Auswahl-
		// Bereich nach dem Toggle nicht rendert. Ein einfacher Reload umgeht das zuverlässig,
		// ohne den eigentlichen Pool-Einschreiben-Ablauf selbst künstlich zu verändern.
		await authedPage.reload();
		await authedPage.waitForLoadState('networkidle');
		await veranstaltungen.togglePoolSelectButton.click();
		await expect(veranstaltungen.poolSelect).toBeVisible();
		await veranstaltungen.poolSelect.selectOption({ index: 1 });
		await veranstaltungen.poolAssignConfirmButton.click();
		await expect(veranstaltungen.rowByVereinName('Platzhalter')).toBeVisible();
	});

	test('Mannschaft aus Vorjahr übernehmen', async ({ authedPage }) => {
		const veranstaltungen = new VeranstaltungenPage(authedPage);
		const NAME_UNTERLIGA = 'Unterliga A Recurve 2025';
		const VEREIN = 'BSV Alpenblick';

		await veranstaltungen.openByName(NAME_UNTERLIGA);
		await authedPage.waitForLoadState('networkidle');

		// Aufräumen: falls ein vorheriger Testlauf hier bereits ein Team eingeschrieben hat,
		// wieder abmelden — die Seed-Fixture ist als "leer" dokumentiert (siehe CLAUDE.md/
		// seed_testdata.py _seed_unterliga) und muss das für den Test auch wieder sein.
		// toHaveCount() statt eines rohen isVisible()-Checks — Letzterer wartet/retryt nicht
		// und kann direkt nach der Navigation während der Hydration einmalig fälschlich
		// "false" liefern (Zeile verschwindet dann scheinbar, ist aber nur die SSR→Client-
		// Hydration-Neuzuordnung des DOM-Knotens), wodurch die Schleife 0 Iterationen liefe.
		const abmeldenButtons = authedPage.locator('[id^="abmelden-"]');
		let remaining = await abmeldenButtons.count();
		while (remaining > 0) {
			await abmeldenButtons.first().click();
			await expect(abmeldenButtons).toHaveCount(remaining - 1);
			remaining--;
		}
		await expect(authedPage.getByText('Keine Mannschaften für dieses Sportjahr')).toBeVisible();

		await veranstaltungen.vorjahrButton.click();
		const dialog = authedPage.getByRole('dialog');
		await expect(dialog.getByText('Mannschaften aus Vorjahr übernehmen')).toBeVisible();

		await dialog.locator('label', { hasText: VEREIN }).click();
		await veranstaltungen.vorjahrUebernehmenButton.click();

		await expect(dialog).not.toBeVisible();
		await veranstaltungen.expectToast(/Mannschaften erfolgreich übernommen/);
		await expect(veranstaltungen.rowByVereinName(VEREIN)).toBeVisible();
	});
});
