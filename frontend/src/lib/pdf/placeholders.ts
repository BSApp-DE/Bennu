import type { DokumentTyp } from '$lib/api/druckvorlagen';

export interface Placeholder {
	name: string;
	beschreibung: string;
}

/**
 * Verfügbare Merge-Feld-Platzhalter je Dokumenttyp, angezeigt im Vorlagen-Editor.
 * Jede Dokument-Migration (WP2-WP9) ergänzt hier ihren eigenen Eintrag, sobald die
 * Merge-Daten-Felder für den jeweiligen Typ feststehen.
 */
export const PLACEHOLDER_CATALOG: Record<DokumentTyp, Placeholder[]> = {
	rueckennummern: [
		{ name: 'vorname', beschreibung: 'Vorname des Schützen' },
		{ name: 'nachname', beschreibung: 'Nachname des Schützen' },
		{ name: 'verein_name', beschreibung: 'Name des Vereins' },
		{ name: 'rueckennummer', beschreibung: 'Rückennummer des Schützen' },
		{ name: 'liga_name', beschreibung: 'Name der Liga' },
		{ name: 'saison', beschreibung: 'Saison im Format "2025/2026"' },
		{ name: 'liga_logo_b64', beschreibung: 'Liga-Logo (Bild-Feld)' }
	],
	lizenzen: [],
	setzliste: [],
	bogenkontrollliste: [],
	meldezettel: [],
	ergebnisliste: [],
	schusszettel: [],
	urkunde: []
};
