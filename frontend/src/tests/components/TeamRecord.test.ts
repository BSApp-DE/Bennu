import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import TeamRecord from '$lib/components/TeamRecord.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({ publicApi: { getTeamRecord: vi.fn() } }));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockGet = publicApi.getTeamRecord as ReturnType<typeof vi.fn>;

function record(over: Record<string, unknown> = {}) {
	return {
		team_id: 3,
		encounters: 3,
		wins: 2,
		draws: 1,
		losses: 0,
		sets_won: 9,
		sets_drawn: 2,
		sets_lost: 4,
		set_win_share: 60,
		set_points_for: 20,
		set_points_against: 10,
		set_point_quota: 66.7,
		...over
	};
}

describe('TeamRecord', () => {
	beforeEach(() => vi.clearAllMocks());

	it('shows spinner, then match, set and set point figures', async () => {
		mockGet.mockResolvedValue(record());
		render(TeamRecord, { teamId: 3 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(await screen.findByText('Siege: 2')).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(3);
		expect(screen.getByText('Unentschieden: 1')).toBeInTheDocument();
		expect(screen.getByText('Niederlagen: 0')).toBeInTheDocument();
		expect(screen.getByText('3 Begegnungen gewertet')).toBeInTheDocument();
		expect(screen.getByText('60.0 % der Sätze gewonnen')).toBeInTheDocument();
		expect(screen.getByText('20:10')).toBeInTheDocument();
		expect(screen.getByText('Quote: 66.7 %')).toBeInTheDocument();
		expect(
			screen.getByRole('img', {
				name: 'Verteilung der Sätze: 9 gewonnen, 2 unentschieden, 4 verloren'
			})
		).toBeInTheDocument();
	});

	it('hides share and quota when they are null but shows open shoot-off sets', async () => {
		mockGet.mockResolvedValue(
			record({
				encounters: 0,
				wins: 0,
				draws: 0,
				losses: 0,
				sets_won: 2,
				sets_drawn: 1,
				sets_lost: 2,
				set_win_share: null,
				set_point_quota: null
			})
		);
		render(TeamRecord, { teamId: 3 });
		expect(await screen.findByText('Siege: 0')).toBeInTheDocument();
		expect(screen.queryByText(/der Sätze gewonnen/)).not.toBeInTheDocument();
		expect(screen.queryByText(/Quote:/)).not.toBeInTheDocument();
	});

	it('shows empty state without encounters and sets', async () => {
		mockGet.mockResolvedValue(
			record({
				encounters: 0,
				wins: 0,
				draws: 0,
				losses: 0,
				sets_won: 0,
				sets_drawn: 0,
				sets_lost: 0,
				set_win_share: null,
				set_points_for: 0,
				set_points_against: 0,
				set_point_quota: null
			})
		);
		render(TeamRecord, { teamId: 3 });
		expect(await screen.findByText('Noch keine gewerteten Begegnungen.')).toBeInTheDocument();
	});

	it('reports errors via toast', async () => {
		const err = new Error('boom');
		mockGet.mockRejectedValue(err);
		render(TeamRecord, { teamId: 3 });
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		expect(screen.getByText('Noch keine gewerteten Begegnungen.')).toBeInTheDocument();
	});

	it('stays silent on 404 (event not running yet)', async () => {
		mockGet.mockRejectedValue({ status: 404 });
		render(TeamRecord, { teamId: 3 });
		expect(await screen.findByText('Noch keine gewerteten Begegnungen.')).toBeInTheDocument();
		expect(toastFromError).not.toHaveBeenCalled();
	});
});
