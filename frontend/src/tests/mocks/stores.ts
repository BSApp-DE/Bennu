import { vi } from 'vitest';
import { readable } from 'svelte/store';

export const page = readable({
	url: new URL('http://localhost/'),
	params: {},
	data: {},
	route: { id: null },
	status: 200,
	error: null,
	form: undefined,
	state: {}
});

export const navigating = readable(null);
export const updated = readable(false);
export const getStores = vi.fn(() => ({ page, navigating, updated }));
