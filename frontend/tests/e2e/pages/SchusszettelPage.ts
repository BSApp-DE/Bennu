import type { Page } from '@playwright/test';
import { expect } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für die Schusszettel-Eingabeseite (Schützenauswahl + Pfeilwert-Eingabe). */
export class SchusszettelPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	/** Wartet, bis die Schützenauswahl-Phase (Mannschaftsmitglieder per API geladen) sichtbar ist. */
	async waitForAuswahlBereit() {
		await expect(this.page.getByText('Nr.:').first()).toBeVisible();
	}

	/** Wählt die Schützen mit den gegebenen Rückennummern auf einer Seite (Heim/Gast) aus. */
	async waehleSchuetzenNachRueckennummer(rueckennummern: number[]) {
		await this.waitForAuswahlBereit();
		for (const nr of rueckennummern) {
			// Kein Leerzeichen zwischen "#<nr>" und dem Namen im Accessible Name (nur
			// visueller Abstand per CSS) — \D statt \s als Trenner nach der Ziffer.
			const buttons = this.page.getByRole('button', { name: new RegExp(`^#${nr}\\D`) });
			// Rückennummer nr existiert bei beiden Mannschaften (Heim + Gast) — count()
			// einmal vorab bestimmen: nach jedem Klick verschwindet der Button aus dieser
			// Query (ausgewählte Buttons zeigen ein Positions-Badge statt "#nr" zuerst),
			// die Kollektion schrumpft also live — .nth(i) auf der schrumpfenden Liste
			// würde nach dem ersten Klick auf einen nicht mehr existierenden Index warten.
			const anzahlMannschaften = await buttons.count();
			for (let i = 0; i < anzahlMannschaften; i++) {
				await buttons.first().click();
			}
			// Auf den DOM-Update warten, bevor die nächste Rückennummer verarbeitet
			// wird — sonst kann ein zu schneller Klick der nächsten Iteration auf ein
			// gerade verschwindendes Element aus dieser Query treffen.
			await expect(buttons).toHaveCount(0);
		}
	}

	get weiterButton() {
		return this.page.getByRole('button', { name: 'Weiter zur Eingabe' });
	}

	/** Klickt die erste Eingabezelle (Heim, Schütze 1, Satz 1, Pfeil 1) und tippt Ziffern für alle 60 Pfeile. */
	async gibAllePfeilwerteEin(wert = 8) {
		const firstCell = this.page.locator('.cell-active');
		await expect(firstCell).toBeVisible();
		for (let i = 0; i < 60; i++) {
			await this.page.keyboard.press(String(wert));
		}
	}

	get saveButton() {
		return this.page.getByRole('button', { name: 'Ergebnisse speichern' });
	}
}
