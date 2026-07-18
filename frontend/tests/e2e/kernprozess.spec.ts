import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { DurchfuehrungPage } from './pages/DurchfuehrungPage';
import { SchusszettelPage } from './pages/SchusszettelPage';
import { TESTLIGA } from './fixtures/test-data';

test.describe('Kern-Fachprozess: Spielplan generieren + Schusszettel eintragen', () => {
	test('Spielplan für Wettkampftag ohne Spielplan erstellen und ein Ergebnis eintragen', async ({
		authedPage
	}) => {
		const durchfuehrung = new DurchfuehrungPage(authedPage);
		const schusszettel = new SchusszettelPage(authedPage);

		await durchfuehrung.gotoUebersicht();
		await durchfuehrung.openWettkampftag(
			TESTLIGA.veranstaltungLaufendName,
			TESTLIGA.wettkampftagOhneSpielplanTag
		);

		// ── Spielplan erstellen ──────────────────────────────────────────────
		await durchfuehrung.createSpielplan();

		// ── Ergebnis für die erste Begegnung eintragen ──────────────────────
		await durchfuehrung.openFirstSchusszettel();

		await schusszettel.waehleSchuetzenNachRueckennummer(TESTLIGA.ersteDreiRueckennummern);
		await expect(schusszettel.weiterButton).toBeEnabled();
		await schusszettel.weiterButton.click();

		await schusszettel.gibAllePfeilwerteEin(8);
		await schusszettel.saveButton.click();
		await schusszettel.expectToast(/Ergebnisse gespeichert/);
	});
});
