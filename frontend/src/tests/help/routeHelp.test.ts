import { describe, it, expect } from 'vitest';
import { getHelpSlugForRoute, ROUTE_HELP_SLUGS } from '$lib/help/routeHelp';

describe('getHelpSlugForRoute', () => {
	it('liefert den gemappten Slug für eine bekannte Route', () => {
		expect(getHelpSlugForRoute('/verwaltung/ligen')).toBe(ROUTE_HELP_SLUGS['/verwaltung/ligen']);
	});

	it('liefert die Migrations-Slugs für die öffentlichen Ligen-Routen (Issue #46)', () => {
		expect(getHelpSlugForRoute('/ligen')).toBe('ligauebersicht');
		expect(getHelpSlugForRoute('/ligen/[liga_id]')).toBe('ligadetailansicht');
	});

	it('liefert den Slug für den Startbildschirm (Issue #46)', () => {
		expect(getHelpSlugForRoute('/')).toBe('startbildschirm');
	});

	it('liefert null für eine Route ohne Mapping', () => {
		expect(getHelpSlugForRoute('/durchfuehrung')).toBeNull();
	});

	it('liefert null für null/undefined (z.B. während der Navigation)', () => {
		expect(getHelpSlugForRoute(null)).toBeNull();
		expect(getHelpSlugForRoute(undefined)).toBeNull();
	});
});
