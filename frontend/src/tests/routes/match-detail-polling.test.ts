import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { readable } from 'svelte/store';
import MatchPage from '../../routes/ligen/[liga_id]/match/[match_id]/+page.svelte';

vi.mock('$app/stores', () => ({
	page: readable({ params: { liga_id: '1', match_id: '7' }, url: new URL('http://localhost/') })
}));
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/components/TeamForecast.svelte', () => ({ default: () => ({}) }));
vi.mock('$lib/api/public', () => ({
	publicApi: { getMatchDetail: vi.fn(), getMatchSatzchance: vi.fn() }
}));

import { publicApi } from '$lib/api/public';

const mockDetail = publicApi.getMatchDetail as ReturnType<typeof vi.fn>;
const mockChance = publicApi.getMatchSatzchance as ReturnType<typeof vi.fn>;

const team = (name: string, nr: number, sp: number | null) => ({
	team_id: nr,
	team_name: name,
	target_number: nr,
	set_points: sp,
	match_points: null,
	sets: [40, null, null, null, null],
	penalty_points: [0, 0, 0, 0, 0],
	shooters: []
});
const detail = (hs: number, as: number) => ({
	match_id: 7,
	round: 1,
	pairing: 1,
	league_name: 'Liga',
	date: '2026-11-20',
	match_day_number: 1,
	home: team('BSC', 1, hs),
	away: team('SV Gast', 2, as)
});
const chance = (running: boolean) => ({
	match_id: 7,
	running,
	set_number: running ? 2 : null,
	home: { total: 0, remaining_arrows: 6 },
	away: { total: 0, remaining_arrows: 6 },
	chances: running ? { home_win: 50, draw: 10, away_win: 40 } : null,
	data_basis: 'shooters'
});

describe('Match page polling', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		vi.useFakeTimers();
		Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true });
	});
	afterEach(() => vi.useRealTimers());

	it('refreshes results together with the set chance and stops when finished', async () => {
		mockDetail.mockResolvedValueOnce(detail(2, 0)).mockResolvedValue(detail(4, 0));
		mockChance.mockResolvedValueOnce(chance(true)).mockResolvedValue(chance(false));
		render(MatchPage);
		await vi.advanceTimersByTimeAsync(0);
		expect(screen.getByText('Nächster Satz 2')).toBeInTheDocument();
		expect(screen.getByText('2:0')).toBeInTheDocument();

		await vi.advanceTimersByTimeAsync(30_000);
		await waitFor(() => expect(screen.getByText('4:0')).toBeInTheDocument());
		expect(screen.queryByText(/Satz 2/)).not.toBeInTheDocument();
		expect(mockDetail).toHaveBeenCalledTimes(2);

		await vi.advanceTimersByTimeAsync(120_000);
		expect(mockDetail).toHaveBeenCalledTimes(2); // beendet → kein weiteres Polling
	});

	it('does not poll a match that is not running', async () => {
		mockDetail.mockResolvedValue(detail(6, 2));
		mockChance.mockResolvedValue(chance(false));
		render(MatchPage);
		await vi.advanceTimersByTimeAsync(120_000);
		expect(mockDetail).toHaveBeenCalledTimes(1);
	});
});
