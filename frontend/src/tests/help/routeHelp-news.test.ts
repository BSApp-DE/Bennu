import { describe, it, expect } from 'vitest';
import { getHelpSlugForRoute } from '$lib/help/routeHelp';

describe('routeHelp News (Issue #98)', () => {
	it('mappt /news auf den Artikel "news"', () => {
		expect(getHelpSlugForRoute('/news')).toBe('news');
	});

	it('/news/[id] hat bewusst keinen Artikel', () => {
		expect(getHelpSlugForRoute('/news/[id]')).toBeNull();
	});
});
