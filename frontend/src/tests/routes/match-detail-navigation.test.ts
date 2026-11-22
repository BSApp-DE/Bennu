import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import MatchPage from '../../routes/ligen/[liga_id]/match/[match_id]/+page.svelte';

const { gotoMock, navCallbacks } = vi.hoisted(() => ({
	gotoMock: vi.fn(),
	navCallbacks: [] as Array<(nav: { from: unknown }) => void>
}));

vi.mock('$app/stores', () => ({
	page: readable({ params: { liga_id: '1', match_id: '7' }, url: new URL('http://localhost/') })
}));
vi.mock('$app/navigation', () => ({
	goto: gotoMock,
	afterNavigate: (cb: (nav: { from: unknown }) => void) => navCallbacks.push(cb)
}));
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/components/TeamForecast.svelte', () => ({ default: () => ({}) }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		getMatchDetail: vi.fn(),
		getMatchSatzchance: vi.fn(() => Promise.resolve({ running: false }))
	}
}));

import { publicApi } from '$lib/api/public';

const team = (name: string, nr: number) => ({
	team_id: nr,
	team_name: name,
	target_number: nr,
	set_points: 0,
	match_points: null,
	sets: [40, null, null, null, null],
	penalty_points: [0, 0, 0, 0, 0],
	shooters: []
});

async function load() {
	render(MatchPage);
	await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
}

describe('Match page – vorheriges/nächstes Match', () => {
	const mockDetail = publicApi.getMatchDetail as ReturnType<typeof vi.fn>;
	const detail = (prev: number | null, next: number | null) => ({
		match_id: 7,
		round: 1,
		pairing: 2,
		previous_match_id: prev,
		next_match_id: next,
		league_name: 'Liga',
		date: '2026-11-20',
		match_day_number: 1,
		home: team('BSC', 1),
		away: team('SV Gast', 2)
	});

	beforeEach(() => {
		vi.clearAllMocks();
		navCallbacks.length = 0;
	});

	it('navigiert per replaceState zur vorherigen und zur nächsten Begegnung', async () => {
		mockDetail.mockResolvedValue(detail(5, 9));
		await load();
		await userEvent.click(await screen.findByRole('button', { name: /Vorheriges Match/ }));
		expect(gotoMock).toHaveBeenLastCalledWith('/ligen/1/match/5', { replaceState: true });
		await userEvent.click(screen.getByRole('button', { name: /Nächstes Match/ }));
		expect(gotoMock).toHaveBeenLastCalledWith('/ligen/1/match/9', { replaceState: true });
	});

	it('deaktiviert die Buttons an Anfang und Ende', async () => {
		mockDetail.mockResolvedValue(detail(null, null));
		await load();
		expect(await screen.findByRole('button', { name: /Vorheriges Match/ })).toBeDisabled();
		expect(screen.getByRole('button', { name: /Nächstes Match/ })).toBeDisabled();
	});
});
