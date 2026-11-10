import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { readable } from 'svelte/store';
import BeamerPage from '../../routes/beamer/[veranstaltung_id]/+page.svelte';

// Tests für Bug #134: Beamer-Polling (sequentiell, Backoff, letzte Daten bleiben sichtbar).

vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/beamer/1?liga=Testliga'),
		params: { veranstaltung_id: '1' },
		data: {},
		route: { id: null },
		status: 200,
		error: null,
		form: undefined,
		state: {}
	}),
	navigating: readable(null),
	updated: readable(false)
}));

vi.mock('$lib/api/public', () => ({ publicApi: { getTabelle: vi.fn() } }));
import { publicApi } from '$lib/api/public';

const getTabelle = publicApi.getTabelle as ReturnType<typeof vi.fn>;
const EINTRAG = {
	position: 1,
	mannschaft_id: 1,
	mannschaft_name: 'SV Test 1',
	matchpunkte: 4,
	matchpunkte_neg: 0,
	satzpunkte_netto: 3
};

describe('Beamer — Polling (Bug #134)', () => {
	beforeEach(() => {
		vi.useFakeTimers();
		getTabelle.mockReset();
	});
	afterEach(() => {
		vi.useRealTimers();
	});

	it('fragt im 5-s-Takt sequentiell ab, nicht jede Sekunde', async () => {
		getTabelle.mockResolvedValue([EINTRAG]);
		render(BeamerPage);
		await vi.advanceTimersByTimeAsync(0);
		expect(getTabelle).toHaveBeenCalledTimes(1);
		await vi.advanceTimersByTimeAsync(4000);
		expect(getTabelle).toHaveBeenCalledTimes(1);
		await vi.advanceTimersByTimeAsync(1100);
		expect(getTabelle).toHaveBeenCalledTimes(2);
	});

	it('wartet auf einen hängenden Request, statt weitere zu stapeln', async () => {
		getTabelle.mockReturnValue(new Promise(() => {}));
		render(BeamerPage);
		await vi.advanceTimersByTimeAsync(10000);
		expect(getTabelle).toHaveBeenCalledTimes(1);
		// nach Timeout (15 s) + Backoff geht es weiter
		await vi.advanceTimersByTimeAsync(20000);
		expect(getTabelle.mock.calls.length).toBeGreaterThanOrEqual(2);
	});

	it('behält bei Fehlern die letzte Tabelle und zeigt einen Hinweis; erholt sich danach', async () => {
		getTabelle.mockResolvedValueOnce([EINTRAG]).mockRejectedValueOnce(new Error('x'));
		render(BeamerPage);
		await vi.advanceTimersByTimeAsync(0);
		expect(screen.getByText('SV Test 1')).toBeInTheDocument();
		await vi.advanceTimersByTimeAsync(5100);
		expect(screen.getByText('SV Test 1')).toBeInTheDocument();
		expect(screen.getByTitle(/Verbindung zum Server gestört/)).toBeInTheDocument();
		getTabelle.mockResolvedValue([EINTRAG]);
		await vi.advanceTimersByTimeAsync(11000);
		expect(screen.queryByTitle(/Verbindung zum Server gestört/)).toBeNull();
	});
});
