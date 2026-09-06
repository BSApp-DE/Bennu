import { describe, it, expect } from 'vitest';
import { getHelpSlugForRoute, ROUTE_HELP_SLUGS } from '$lib/help/routeHelp';

describe('getHelpSlugForRoute', () => {
	it('liefert den gemappten Slug für eine bekannte Route', () => {
		expect(getHelpSlugForRoute('/verwaltung/ligen')).toBe(ROUTE_HELP_SLUGS['/verwaltung/ligen']);
	});

	it('liefert null für eine Route ohne Mapping', () => {
		expect(getHelpSlugForRoute('/durchfuehrung')).toBeNull();
	});

	it('liefert null für null/undefined (z.B. während der Navigation)', () => {
		expect(getHelpSlugForRoute(null)).toBeNull();
		expect(getHelpSlugForRoute(undefined)).toBeNull();
	});
});
