#!/usr/bin/env node
/*
 * Erzeugt den Schusszettel für Übung 6 im ORIGINAL-Layout der App:
 * trägt Match 1 (Begegnung #1 und #2) per Playwright ein und lädt über
 * „Druckdaten → Schusszettel“ das PDF der App herunter.
 *
 * Voraussetzungen
 *   - Backend und Frontend laufen (z. B. `npm run dev` + `manage.py runserver 8001`),
 *     und zwar gegen eine WEGWERF-DATENBANK: `seed_training_uebung` löscht alle Daten!
 *   - Zustand vor Übung 6 ist hergestellt: `python manage.py seed_training_uebung 6`
 *   - Playwright ist im Frontend installiert (`npm ci` in frontend/)
 *   - `python manage.py training_pdfs` wurde ausgeführt (schreibt schusszettel-daten.json)
 *
 * Aufruf (im Repo-Root)
 *   TRAINING_PASSWORD=... node training/werkzeuge/schusszettel-exportieren.cjs [Ziel.pdf]
 *   Optional: BASE_URL (Default http://localhost:5173)
 *
 * Ergebnis: ein PDF mit ALLEN 12 Begegnungen (A4, ein Blatt je Begegnung). Für die Übung
 * werden nur die ersten beiden Blätter gebraucht — beim Drucken „Seiten 1-2“ wählen oder
 * die Seiten 1-2 als neues PDF speichern (Datei `training/teilnehmer/schusszettel-uebung6.pdf`).
 */

const path = require('path');
const { chromium } = require(path.join(__dirname, '../../frontend/node_modules/playwright'));
const daten = require('./schusszettel-daten.json');

const BASE = process.env.BASE_URL || 'http://localhost:5173';
const PASSWORT = process.env.TRAINING_PASSWORD;
const ZIEL = path.resolve(process.argv[2] || path.join(__dirname, 'schusszettel-komplett.pdf'));

if (!PASSWORT) {
	console.error('TRAINING_PASSWORD muss gesetzt sein.');
	process.exit(1);
}

async function anmelden(page) {
	await page.goto(BASE + '/login');
	await page.locator('#username').fill('training_ausrichter');
	await page.locator('#password').fill(PASSWORT);
	await page.getByRole('button', { name: 'Anmelden' }).click();
	await page.waitForURL(BASE + '/', { timeout: 90_000 });
}

async function begegnungEintragen(page, tagUrl, index, d) {
	await page.goto(tagUrl);
	await page.waitForTimeout(1500);
	await page.getByRole('link', { name: /Schusszettel/ }).nth(index).click();
	await page.waitForTimeout(1000);

	// Schützen Nr. 1 bis 3 beider Mannschaften wählen
	for (const id of ['heim-nr-input', 'gast-nr-input']) {
		for (const n of [1, 2, 3]) {
			await page.locator('#' + id).fill(String(n));
			await page.locator('#' + id).press('Enter');
		}
	}
	await page.getByRole('button', { name: /Weiter zur Eingabe/ }).click();
	await page.waitForTimeout(800);

	// Pfeilwerte: Satz für Satz, Schütze für Schütze; „+“ = 10
	const tippe = async (seite) => {
		for (const satz of d.saetze) {
			for (const [p1, p2] of satz[seite]) {
				for (const wert of [p1, p2]) await page.keyboard.type(wert === 10 ? '+' : String(wert));
			}
		}
	};
	await tippe('home');
	// Nach 5 Sätzen springt der Cursor selbst zur Gast-Seite; sonst mit „-“ wechseln
	if (d.saetze.length < 5) await page.keyboard.type('-');
	await tippe('away');

	// Ringabzug (Strafpunkte): je Satz ein Feld in der Zeile „Ringabz.“
	for (const [zeile, seite] of [[0, 'home'], [1, 'away']]) {
		for (let satz = 0; satz < 5; satz++) {
			const straf = d.strafpunkte[seite][satz];
			if (straf) {
				await page.locator('tr', { hasText: 'Ringabz.' }).nth(zeile).locator('input').nth(satz).fill(String(straf));
			}
		}
	}
	await page.getByRole('button', { name: /Ergebnisse speichern/ }).click();
	await page.waitForTimeout(1500);
}

(async () => {
	const browser = await chromium.launch();
	const ctx = await browser.newContext({ viewport: { width: 1440, height: 810 }, locale: 'de-DE' });
	const page = await ctx.newPage();

	await anmelden(page);
	await page.goto(BASE + '/durchfuehrung');
	await page.locator('a[href^="/durchfuehrung/"]').first().click();
	await page.waitForTimeout(1200);
	const tagUrl = page.url();

	await begegnungEintragen(page, tagUrl, 0, daten.b1);
	await begegnungEintragen(page, tagUrl, 1, daten.b2);

	await page.goto(tagUrl);
	await page.waitForTimeout(1500);
	await page.locator('button:has-text("Schusszettel")').last().click();
	const download = page.waitForEvent('download', { timeout: 30_000 });
	await page.waitForTimeout(4000); // Die Vorschau wird im Browser erzeugt
	await page.getByRole('button', { name: /Herunterladen/ }).click();
	await (await download).saveAs(ZIEL);
	console.log('Gespeichert:', ZIEL);
	await browser.close();
})().catch((e) => {
	console.error(e.message.split('\n').slice(0, 6).join('\n'));
	process.exit(1);
});
