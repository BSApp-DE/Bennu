import { readFileSync } from 'fs';
import { PDFDocument } from 'pdf-lib';
import { expect } from '@playwright/test';
import { test } from './fixtures/auth';
import { DurchfuehrungPage } from './pages/DurchfuehrungPage';
import { DruckModalPage } from './pages/DruckModalPage';
import { VereinePage } from './pages/VereinePage';
import { VeranstaltungenPage } from './pages/VeranstaltungenPage';
import { TESTLIGA, VEREIN_NAMEN } from './fixtures/test-data';

test.describe('PDF-Erzeugung (DruckModal, Issue #4)', () => {
	test('Schusszettel (28 Seiten, Web-Worker-Pfad) und Rückennummern von der Durchführungsseite', async ({
		authedPage
	}) => {
		// Erhöhtes Test-Timeout (Standard 30s): Spielplan-Erstellung für eine 8er-Liga
		// (28 Begegnungen) + PDF-Generierung mit bis zu 28 Seiten im Web-Worker kann das
		// überschreiten. 60s war auf langsameren CI-Runnern zu knapp (waitUntilReady(55000)
		// ließ nur 5s Puffer für Download + Assertions — in der Pipeline am 15.08.2026 exakt
		// bei 55000ms gescheitert, Generierung allein brauchte dort länger). 120s reichte auf
		// Chromium/WebKit, aber nicht auf Firefox (16.08.2026: exakt bei 110000ms gescheitert,
		// 193× "disabled" gepollt — Firefox generiert die 28-Seiten-PDF im Web-Worker dort
		// spürbar langsamer als die anderen beiden Browser-Projekte).
		test.setTimeout(180000);
		const durchfuehrung = new DurchfuehrungPage(authedPage);
		const druckModal = new DruckModalPage(authedPage);

		await durchfuehrung.gotoUebersicht();
		await durchfuehrung.openWettkampftag(
			TESTLIGA.veranstaltungLaufendName,
			TESTLIGA.wettkampftagOhneSpielplanTag
		);
		// Voller Spielplan (8er-Liga → 7 Runden × 4 Begegnungen = 28 Begegnungen) nötig,
		// damit der Schusszettel tatsächlich 28 Seiten hat und den Web-Worker-Pfad trifft
		// (generate.worker.ts) statt eines trivial kurzen Dokuments.
		await durchfuehrung.createSpielplan();

		// ── Schusszettel: viele Seiten → Web-Worker-Pfad ────────────────────
		await durchfuehrung.druckButton('Schusszettel').click();
		// waitUntilReady()s Default-Timeout (30s) reicht bei 28 Seiten auf langsameren
		// CI-Runnern nicht aus (lokal bereits ~28s) — expliziter Timeout innerhalb des oben
		// gesetzten 180s-Test-Budgets, Rest bleibt für Download + Assertions.
		await druckModal.waitUntilReady(170000);
		const schusszettelDownload = await druckModal.download();
		const schusszettelPath = await schusszettelDownload.path();
		expect(schusszettelPath).not.toBeNull();
		const schusszettelBytes = readFileSync(schusszettelPath!);
		expect(schusszettelBytes.length).toBeGreaterThan(0);
		const schusszettelPdf = await PDFDocument.load(schusszettelBytes);
		expect(schusszettelPdf.getPageCount()).toBe(28);
		await druckModal.close();

		// ── Rückennummern: einfacherer Dokumenttyp als Gegenprobe ───────────
		await durchfuehrung.druckButton('Rückennummern').click();
		await druckModal.waitUntilReady();
		const rueckennummernDownload = await druckModal.download();
		const rueckennummernPath = await rueckennummernDownload.path();
		expect(rueckennummernPath).not.toBeNull();
		expect(readFileSync(rueckennummernPath!).length).toBeGreaterThan(0);
		await druckModal.close();
	});

	test('Lizenzen (Mannschaft-scoped) von der Vereins-Detailseite', async ({ authedPage }) => {
		const vereine = new VereinePage(authedPage);
		const druckModal = new DruckModalPage(authedPage);

		await vereine.openByName(VEREIN_NAMEN[0]);
		await vereine.dlLizenzenButton.click();
		await druckModal.waitUntilReady();
		const download = await druckModal.download();
		const path = await download.path();
		expect(path).not.toBeNull();
		expect(readFileSync(path!).length).toBeGreaterThan(0);
	});

	test('Abrechnung (Veranstaltung-scoped) von der Veranstaltungs-Detailseite', async ({
		authedPage
	}) => {
		const veranstaltungen = new VeranstaltungenPage(authedPage);
		const druckModal = new DruckModalPage(authedPage);

		await veranstaltungen.openByName(TESTLIGA.veranstaltungLaufendName);
		await veranstaltungen.abrechnungDruckenButton.click();
		await druckModal.waitUntilReady();
		const download = await druckModal.download();
		const path = await download.path();
		expect(path).not.toBeNull();
		expect(readFileSync(path!).length).toBeGreaterThan(0);
	});
});
