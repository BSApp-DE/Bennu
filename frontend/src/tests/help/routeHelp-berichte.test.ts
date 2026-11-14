import { describe, it, expect } from 'vitest';
import { getHelpSlugForRoute } from '$lib/help/routeHelp';

describe('routeHelp Liga-Berichte-Verwaltung (Issue #151)', () => {
	it('mappt Übersicht und Formular auf je einen eigenen Artikel', () => {
		expect(getHelpSlugForRoute('/verwaltung/berichte')).toBe('verwaltungberichte');
		expect(getHelpSlugForRoute('/verwaltung/berichte/[id]')).toBe('berichtbearbeiten');
	});
});
