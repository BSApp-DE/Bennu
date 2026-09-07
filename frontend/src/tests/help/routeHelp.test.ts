import { describe, it, expect } from 'vitest';
import { getHelpSlugForRoute, ROUTE_HELP_SLUGS } from '$lib/help/routeHelp';

describe('getHelpSlugForRoute', () => {
	it('liefert den gemappten Slug für eine bekannte Route', () => {
		expect(getHelpSlugForRoute('/verwaltung/ligen')).toBe(ROUTE_HELP_SLUGS['/verwaltung/ligen']);
	});

	it('liefert die Slugs für Verwaltung-Ligen/Liga-bearbeiten (Issue #46, löst den #43-Platzhalter ab)', () => {
		expect(getHelpSlugForRoute('/verwaltung/ligen')).toBe('verwaltungligen');
		expect(getHelpSlugForRoute('/verwaltung/ligen/[id]')).toBe('ligabearbeiten');
	});

	it('liefert die Migrations-Slugs für die öffentlichen Ligen-Routen (Issue #46)', () => {
		expect(getHelpSlugForRoute('/ligen')).toBe('ligauebersicht');
		expect(getHelpSlugForRoute('/ligen/[liga_id]')).toBe('ligadetailansicht');
	});

	it('liefert den Slug für den Startbildschirm (Issue #46)', () => {
		expect(getHelpSlugForRoute('/')).toBe('startbildschirm');
	});

	it('liefert den Slug für die Vereine-Seite (Issue #46)', () => {
		expect(getHelpSlugForRoute('/vereine')).toBe('vereine');
	});

	it('liefert die Slugs für Vereinsdetails/Mannschaft/Schütze (Issue #46)', () => {
		expect(getHelpSlugForRoute('/vereine/[id]')).toBe('vereinsdetails');
		expect(getHelpSlugForRoute('/mannschaften/[id]')).toBe('mannschaft');
		expect(getHelpSlugForRoute('/schuetzen/[id]')).toBe('schuetze');
	});

	it('liefert den Slug für die Verwaltungs-Übersicht (Issue #46)', () => {
		expect(getHelpSlugForRoute('/verwaltung')).toBe('verwaltung');
	});

	it('liefert die Slugs für Verwaltung-Vereine/Verein-bearbeiten (Issue #46)', () => {
		expect(getHelpSlugForRoute('/verwaltung/vereine')).toBe('verwaltungvereine');
		expect(getHelpSlugForRoute('/verwaltung/vereine/[id]')).toBe('vereinbearbeiten');
	});

	it('liefert den Slug für die admin-seitige Mannschaftsverwaltung (Issue #46)', () => {
		expect(getHelpSlugForRoute('/verwaltung/mannschaften/[id]')).toBe('mannschaftverwalten');
	});

	it('liefert die Slugs für Verwaltung-Mitglieder/Mitglied-bearbeiten (Issue #46)', () => {
		expect(getHelpSlugForRoute('/verwaltung/mitglieder')).toBe('verwaltungmitglieder');
		expect(getHelpSlugForRoute('/verwaltung/mitglieder/[id]')).toBe('mitgliedbearbeiten');
	});

	it('liefert die Slugs für Regionen und die Mannschafts-Übersicht (Issue #46, kein BookStack-Pendant)', () => {
		expect(getHelpSlugForRoute('/verwaltung/regionen')).toBe('regionen');
		expect(getHelpSlugForRoute('/verwaltung/mannschaften')).toBe('mannschaftenuebersicht');
	});

	it('liefert die Slugs für Verwaltung-Druckvorlagen/Druckvorlage-bearbeiten (Issue #46)', () => {
		expect(getHelpSlugForRoute('/verwaltung/druckvorlagen')).toBe('verwaltungdruckvorlagen');
		expect(getHelpSlugForRoute('/verwaltung/druckvorlagen/[id]')).toBe('druckvorlagebearbeiten');
	});

	it('liefert null für eine Route ohne Mapping', () => {
		expect(getHelpSlugForRoute('/verwaltung/benutzer')).toBeNull();
	});

	it('liefert null für null/undefined (z.B. während der Navigation)', () => {
		expect(getHelpSlugForRoute(null)).toBeNull();
		expect(getHelpSlugForRoute(undefined)).toBeNull();
	});
});
