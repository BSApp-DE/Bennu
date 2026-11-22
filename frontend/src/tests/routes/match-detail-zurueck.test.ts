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

describe('Match page – Zurück-Button', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		navCallbacks.length = 0;
		(publicApi.getMatchDetail as ReturnType<typeof vi.fn>).mockResolvedValue({
			match_id: 7,
			round: 1,
			pairing: 1,
			league_name: 'Liga',
			date: '2026-11-20',
			match_day_number: 1,
			home: team('BSC', 1),
			away: team('SV Gast', 2)
		});
	});

	it('führt nach interner Navigation per Browser-Verlauf zurück', async () => {
		const back = vi.spyOn(history, 'back').mockImplementation(() => {});
		await load();
		navCallbacks.forEach((cb) => cb({ from: { url: new URL('http://localhost/ligen?liga=1') } }));
		await userEvent.click(await screen.findByRole('button', { name: 'Zurück' }));
		expect(back).toHaveBeenCalled();
		expect(gotoMock).not.toHaveBeenCalled();
	});

	it('führt bei Direktaufruf zum Ergebnisse-Reiter der Liga', async () => {
		const back = vi.spyOn(history, 'back').mockImplementation(() => {});
		await load();
		navCallbacks.forEach((cb) => cb({ from: null }));
		await userEvent.click(await screen.findByRole('button', { name: 'Zurück' }));
		expect(gotoMock).toHaveBeenCalledWith('/ligen/1?tab=ergebnisse');
		expect(back).not.toHaveBeenCalled();
	});
});
