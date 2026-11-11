import type { DokumentTyp } from '$lib/api/druckvorlagen';

export type PlaceholderKind = 'text' | 'image' | 'table';

export interface Placeholder {
	name: string;
	beschreibung: string;
	/**
	 * 'text': Feld im Designer als "Nur Lesen" markieren, danach `{name}` frei in den
	 * Textinhalt schreiben — beliebig oft wiederverwendbar, auch mitten in Fließtext.
	 * 'image': Feld NICHT "Nur Lesen" markieren; stattdessen im Eigenschaften-Panel den
	 * Feldnamen exakt auf diesen Platzhalternamen setzen (pdfme wertet `{ausdruck}`-Syntax
	 * nur bei Text-Feldern aus, ein Bild braucht den passenden Feldnamen als Merge-Key).
	 * 'table': wie 'image' — Tabellen-Feld NICHT "Nur Lesen" markieren, Feldnamen exakt auf
	 * diesen Platzhalternamen setzen. Liefert automatisch eine Zeile pro Datensatz (z.B. ein
	 * Wettkampftag), Zeilenzahl variiert je nach Kontext.
	 */
	kind: PlaceholderKind;
}

/**
 * Verfügbare Merge-Feld-Platzhalter je Dokumenttyp, angezeigt im Vorlagen-Editor.
 * Jede Dokument-Migration (WP2-WP9) ergänzt hier ihren eigenen Eintrag, sobald die
 * Merge-Daten-Felder für den jeweiligen Typ feststehen.
 */
export const PLACEHOLDER_CATALOG: Record<DokumentTyp, Placeholder[]> = {
	rueckennummern: [
		{ name: 'vorname', beschreibung: 'Vorname des Schützen', kind: 'text' },
		{ name: 'nachname', beschreibung: 'Nachname des Schützen', kind: 'text' },
		{ name: 'verein_name', beschreibung: 'Name des Vereins', kind: 'text' },
		{ name: 'mannschaft_name', beschreibung: 'Name der Mannschaft (Verein + Nummer)', kind: 'text' },
		{ name: 'rueckennummer', beschreibung: 'Rückennummer des Schützen', kind: 'text' },
		{ name: 'liga_name', beschreibung: 'Name der Liga', kind: 'text' },
		{ name: 'saison', beschreibung: 'Saison im Format "2025/2026"', kind: 'text' },
		{ name: 'liga_logo_b64', beschreibung: 'Liga-Logo', kind: 'image' }
	],
	lizenzen: [
		{ name: 'vorname', beschreibung: 'Vorname des Schützen', kind: 'text' },
		{ name: 'nachname', beschreibung: 'Nachname des Schützen', kind: 'text' },
		{ name: 'verein_name', beschreibung: 'Name des Vereins', kind: 'text' },
		{ name: 'mannschaft_name', beschreibung: 'Name der Mannschaft', kind: 'text' },
		{ name: 'rueckennummer', beschreibung: 'Rückennummer des Schützen', kind: 'text' },
		{ name: 'lizenznummer', beschreibung: 'Lizenznummer des Schützen', kind: 'text' },
		{ name: 'liga_name', beschreibung: 'Name der Liga', kind: 'text' },
		{ name: 'sportjahr', beschreibung: 'Sportjahr, z.B. 2025', kind: 'text' },
		{ name: 'liga_logo_b64', beschreibung: 'Liga-Logo', kind: 'image' },
		{
			name: 'wettkampftage',
			beschreibung: 'Nachweis-Tabelle: eine Zeile pro Wettkampftag der Veranstaltung',
			kind: 'table'
		}
	],
	setzliste: [
		{ name: 'liga_name', beschreibung: 'Name der Liga', kind: 'text' },
		{ name: 'veranstaltung_name', beschreibung: 'Name der Veranstaltung', kind: 'text' },
		{ name: 'wettkampftag_tag', beschreibung: 'Laufende Nummer des Wettkampftags', kind: 'text' },
		{ name: 'wettkampftag_datum', beschreibung: 'Datum des Wettkampftags', kind: 'text' },
		{ name: 'wettkampftag_uhrzeit', beschreibung: 'Beginnzeit des Wettkampftags', kind: 'text' },
		{ name: 'wettkampftag_ort', beschreibung: 'Austragungsort des Wettkampftags', kind: 'text' },
		{
			name: 'tabelle',
			beschreibung: 'Runden×Bahnen-Tabelle: eine Zeile pro Runde, Spalten je Bahnen-Paar',
			kind: 'table'
		}
	],
	bogenkontrollliste: [
		{ name: 'liga_name', beschreibung: 'Name der Liga', kind: 'text' },
		{ name: 'veranstaltung_name', beschreibung: 'Name der Veranstaltung', kind: 'text' },
		{ name: 'wettkampftag_tag', beschreibung: 'Laufende Nummer des Wettkampftags', kind: 'text' },
		{ name: 'wettkampftag_datum', beschreibung: 'Datum des Wettkampftags', kind: 'text' },
		{ name: 'wettkampftag_ort', beschreibung: 'Austragungsort des Wettkampftags', kind: 'text' },
		...[1, 2, 3, 4].flatMap((n): Placeholder[] => [
			{
				name: `team${n}_name`,
				beschreibung: `Name der ${n}. Mannschaft auf dieser Seite (Verein + Nummer), leer wenn Slot ungenutzt`,
				kind: 'text'
			},
			{
				name: `team${n}_verein_name`,
				beschreibung: `Vereinsname der ${n}. Mannschaft`,
				kind: 'text'
			},
			{
				name: `team${n}_tabelle`,
				beschreibung: `Mitglieder-Tabelle der ${n}. Mannschaft: eine Zeile pro Schütze (+ Nachmeldezeile), Spalten für RNR./Name/Anw./Bogen-OK/M1-M7/Bemerkungen`,
				kind: 'table'
			}
		])
	],
	meldezettel: [
		{ name: 'liga_name', beschreibung: 'Name der Liga', kind: 'text' },
		{ name: 'wettkampftag_tag', beschreibung: 'Laufende Nummer des Wettkampftags', kind: 'text' },
		{ name: 'wettkampftag_datum', beschreibung: 'Datum des Wettkampftags', kind: 'text' },
		{ name: 'wettkampftag_ort', beschreibung: 'Austragungsort des Wettkampftags', kind: 'text' },
		{ name: 'ausrichter_name', beschreibung: 'Name des ausrichtenden Vereins', kind: 'text' },
		{ name: 'team_name', beschreibung: 'Name der Mannschaft (Verein + Nummer)', kind: 'text' },
		{ name: 'verein_name', beschreibung: 'Name des Vereins', kind: 'text' },
		{
			name: 'schuetzen_col1',
			beschreibung: 'Schützen-Liste, linke Spalte (mehrzeiliger Text: Rückennummer + Name)',
			kind: 'text'
		},
		{
			name: 'schuetzen_col2',
			beschreibung: 'Schützen-Liste, rechte Spalte (mehrzeiliger Text: Rückennummer + Name)',
			kind: 'text'
		},
		{ name: 'schuetzen_anzahl', beschreibung: 'Anzahl gemeldeter Schützen', kind: 'text' },
		...[1, 2, 3, 4, 5, 6, 7].flatMap((n): Placeholder[] => [
			{
				name: `match${n}_nr`,
				beschreibung: `Runden-Nummer des ${n}. Matches dieser Mannschaft, leer wenn Slot ungenutzt`,
				kind: 'text'
			},
			{ name: `match${n}_scheibe`, beschreibung: `Scheibennummer des ${n}. Matches`, kind: 'text' },
			{
				name: `match${n}_gegner_name`,
				beschreibung: `Gegner-Mannschaft des ${n}. Matches`,
				kind: 'text'
			}
		])
	],
	ergebnisliste: [
		{ name: 'liga_name', beschreibung: 'Name der Liga', kind: 'text' },
		{ name: 'wettkampftag_tag', beschreibung: 'Laufende Nummer des Wettkampftags', kind: 'text' },
		{ name: 'sportjahr', beschreibung: 'Sportjahr, z.B. 2025', kind: 'text' },
		{ name: 'sportjahr_ende', beschreibung: 'Sportjahr + 1, z.B. 2026', kind: 'text' },
		...[1, 2, 3, 4, 5, 6, 7].flatMap((n): Placeholder[] => [
			{
				name: `round${n}_nr`,
				beschreibung: `Runden-Nummer des ${n}. Runden-Blocks, leer wenn Slot ungenutzt`,
				kind: 'text'
			},
			{
				name: `round${n}_tabelle`,
				beschreibung: `Begegnungs-Tabelle des ${n}. Runden-Blocks (Heim/S1-S5/Gast/S1-S5/Satzpunkte/Matchpunkte)`,
				kind: 'table'
			}
		]),
		{
			name: 'standings_tabelle',
			beschreibung: 'Tabellenstand nach diesem Wettkampftag: eine Zeile pro Mannschaft',
			kind: 'table'
		}
	],
	schusszettel: [
		{ name: 'wettkampftag_tag', beschreibung: 'Laufende Nummer des Wettkampftags', kind: 'text' },
		...['erste_', 'zweite_'].flatMap((p): Placeholder[] => [
			{
				name: `${p}team_name`,
				beschreibung: 'Eigener Team-Name dieser Zettel-Hälfte',
				kind: 'text'
			},
			{ name: `${p}heim_name`, beschreibung: 'Name der Heim-Mannschaft', kind: 'text' },
			{ name: `${p}gast_name`, beschreibung: 'Name der Gast-Mannschaft', kind: 'text' },
			{ name: `${p}nr`, beschreibung: 'Match-Nummer', kind: 'text' },
			{ name: `${p}scheibennummer`, beschreibung: 'Scheibennummer', kind: 'text' },
			{
				name: `${p}stechen_hinweis`,
				beschreibung: 'Warnhinweis bei 5:5-Satzgleichstand (KO), leer wenn nicht zutreffend',
				kind: 'text'
			},
			{
				name: `${p}schuetzen_tabelle`,
				beschreibung:
					'Schützen-Tabelle: 3 Schützen-Zeilen + Summe-Zeile, Spalten je Satz × Pfeil1/Pfeil2',
				kind: 'table'
			},
			{
				name: `${p}ringabzug_tabelle`,
				beschreibung: 'Ringabzug-Tabelle: eine Zeile pro Satz',
				kind: 'table'
			},
			{
				name: `${p}score_summary_tabelle`,
				beschreibung: 'Mini-Ergebnisraster: Heim-/Gast-Zeile mit Satzpunkte/Matchpunkte',
				kind: 'table'
			},
			{
				name: `${p}qr_base64`,
				beschreibung: 'QR-Code zur externen App (leer wenn nicht konfiguriert)',
				kind: 'image'
			}
		])
	],
	urkunde: [
		{
			name: 'mannschaft_name',
			beschreibung: 'Name der Mannschaft (Verein + Nummer)',
			kind: 'text'
		},
		{ name: 'verein_name', beschreibung: 'Name des Vereins', kind: 'text' },
		{ name: 'liga_name', beschreibung: 'Name der Liga', kind: 'text' },
		{ name: 'saison', beschreibung: 'Saison im Format "2025/2026"', kind: 'text' },
		{ name: 'sportjahr', beschreibung: 'Sportjahr, z.B. 2025', kind: 'text' },
		{ name: 'wettkampftag_datum', beschreibung: 'Datum des Wettkampftags', kind: 'text' },
		{ name: 'wettkampftag_ort', beschreibung: 'Austragungsort des Wettkampftags', kind: 'text' },
		{ name: 'ausrichter_name', beschreibung: 'Name des ausrichtenden Vereins', kind: 'text' },
		{
			name: 'platzierung',
			beschreibung: 'Platzierung der Mannschaft in der Tabelle',
			kind: 'text'
		},
		{ name: 'matchpunkte', beschreibung: 'Matchpunkte der Mannschaft', kind: 'text' },
		{
			name: 'satzpunkte_netto',
			beschreibung: 'Satzpunkte-Differenz (positiv minus negativ)',
			kind: 'text'
		},
		{ name: 'liga_logo_b64', beschreibung: 'Liga-Logo', kind: 'image' }
	],
	mannschaftsschild: [
		{
			name: 'mannschaft_bezeichnung',
			beschreibung:
				'Vereinsname (+ Mannschaftsnummer, wenn der Verein mehrere Mannschaften in der Veranstaltung hat)',
			kind: 'text'
		},
		{ name: 'veranstaltung_name', beschreibung: 'Name der Veranstaltung', kind: 'text' }
	],
	abrechnung: [
		{ name: 'veranstaltung_name', beschreibung: 'Name der Veranstaltung', kind: 'text' },
		{ name: 'liga_name', beschreibung: 'Name der Liga', kind: 'text' },
		{ name: 'sportjahr', beschreibung: 'Sportjahr der Veranstaltung', kind: 'text' },
		{ name: 'print_date', beschreibung: 'Datum der PDF-Erstellung', kind: 'text' },
		{
			name: 'ligaleiter_name',
			beschreibung:
				'Name (oder E-Mail) des verantwortlichen Ligaleiters, leer falls keiner gesetzt',
			kind: 'text'
		},
		{
			name: 'gesamtsumme',
			beschreibung: 'Gesamtsumme über alle Mannschaften der Veranstaltung',
			kind: 'text'
		},
		{
			name: 'tabelle',
			beschreibung:
				'Vereinsnummer/Verein/Mannschaft-Tabelle: eine Zeile pro Mannschaft (Vereinsnr., Verein, Mannschaft, Wettkampftage, Startgeld/Tag, Gesamt), Platzhalter-Mannschaften ausgeschlossen',
			kind: 'table'
		}
	],
	aushang: [
		{ name: 'liga_name', beschreibung: 'Name der Liga', kind: 'text' },
		{ name: 'saison', beschreibung: 'Saison im Format "2025/2026"', kind: 'text' },
		{ name: 'wettkampftag_nr', beschreibung: 'Laufende Nummer des Wettkampftags', kind: 'text' },
		{ name: 'datum', beschreibung: 'Datum des Wettkampftags', kind: 'text' },
		{ name: 'beginn', beschreibung: 'Beginnzeit des Wettkampftags', kind: 'text' },
		{
			name: 'ort',
			beschreibung: 'Austragungsort (Straße, PLZ + Ort, Ortsinfo; leere Teile entfallen)',
			kind: 'text'
		},
		{
			name: 'ausrichter',
			beschreibung: 'Name des ausrichtenden Vereins, leer falls keiner gesetzt',
			kind: 'text'
		},
		{
			name: 'qr_url',
			beschreibung: 'Adresse der Ligatabelle als Text (Ziel des QR-Codes)',
			kind: 'text'
		},
		{ name: 'liga_logo_base64', beschreibung: 'Liga-Logo', kind: 'image' },
		{
			name: 'qr_base64',
			beschreibung: 'QR-Code zur aktuellen Ligatabelle (öffentliche Liga-Seite)',
			kind: 'image'
		}
	],
	finalbaum: [
		...['vf1', 'vf2', 'vf3', 'vf4', 'hf1', 'hf2', 'finale', 'platz3'].flatMap(
			(p): Placeholder[] => [
				{
					name: `${p}_heim_name`,
					beschreibung:
						'Name der Heim-Mannschaft (leer solange Sieger einer Vorrunde noch nicht feststeht)',
					kind: 'text'
				},
				{
					name: `${p}_gast_name`,
					beschreibung:
						'Name der Gast-Mannschaft (leer solange Sieger einer Vorrunde noch nicht feststeht)',
					kind: 'text'
				},
				{
					name: `${p}_heim_satzpunkte`,
					beschreibung: 'Satzpunkte der Heim-Mannschaft, leer falls noch nicht erfasst',
					kind: 'text'
				},
				{
					name: `${p}_gast_satzpunkte`,
					beschreibung: 'Satzpunkte der Gast-Mannschaft, leer falls noch nicht erfasst',
					kind: 'text'
				}
			]
		)
	]
};
