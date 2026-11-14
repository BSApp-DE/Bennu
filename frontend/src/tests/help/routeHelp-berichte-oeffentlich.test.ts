import { describe, it, expect } from 'vitest';
import { getHelpSlugForRoute } from '$lib/help/routeHelp';

describe('routeHelp öffentliche Liga-Berichte (Issue #152)', () => {
	it('mappt Liste und Detail auf je einen eigenen Artikel', () => {
		expect(getHelpSlugForRoute('/berichte')).toBe('berichte');
		expect(getHelpSlugForRoute('/berichte/[id]')).toBe('berichtdetail');
	});
});
