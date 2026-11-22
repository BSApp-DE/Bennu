import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Page from '../../routes/mannschaften/[id]/+page.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$app/stores', async () => {
	const { readable } = await import('svelte/store');
	return {
		page: readable({ params: { id: '3' }, url: new URL('http://localhost/mannschaften/3') })
	};
});
vi.mock('$lib/api/public', () => ({
	publicApi: {
		getMannschaftDetail: vi.fn(),
		getTeamRecord: vi.fn(),
		listMannschaften: vi.fn(),
		getTeamComparison: vi.fn(),
		getTeamResultProfile: vi.fn(),
		getTeamStandingsHistory: vi.fn(),
		getTeamCloseResults: vi.fn(),
		getTeamComeback: vi.fn()
	}
}));

import { publicApi } from '$lib/api/public';

const detail = (event: unknown) => ({
	id: 3,
	name: 'BSC 1',
	number: 1,
	description: '',
	photo_url: null,
	club: { id: 1, name: 'BSC' },
	event,
	members: []
});

describe('Mannschaftsseite — Statistik-Bereich', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(publicApi.getTeamRecord as ReturnType<typeof vi.fn>).mockResolvedValue({
			team_id: 3,
			encounters: 1,
			wins: 1,
			draws: 0,
			losses: 0,
			sets_won: 4,
			sets_drawn: 0,
			sets_lost: 1,
			set_win_share: 80,
			set_points_for: 8,
			set_points_against: 2,
			set_point_quota: 80
		});
	});

	it('shows the statistics card with the Bilanz tab for a team in an event', async () => {
		(publicApi.getMannschaftDetail as ReturnType<typeof vi.fn>).mockResolvedValue(
			detail({ id: 5, league_id: 2, league_name: 'Liga A', season: '2025/2026' })
		);
		render(Page);
		expect(await screen.findByText('Statistiken')).toBeInTheDocument();
		expect(screen.getByRole('button', { name: 'Bilanz' })).toHaveClass('active');
		expect(await screen.findByText('Siege: 1')).toBeInTheDocument();
		expect(publicApi.getTeamRecord).toHaveBeenCalledWith(3);
	});

	it('switches to the Direkter Vergleich tab', async () => {
		(publicApi.getMannschaftDetail as ReturnType<typeof vi.fn>).mockResolvedValue(
			detail({ id: 5, league_id: 2, league_name: 'Liga A', season: '2025/2026' })
		);
		(publicApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 3, name: 'BSC 1' },
			{ id: 4, name: 'SV Gast 2' }
		]);
		render(Page);
		await userEvent.click(await screen.findByRole('button', { name: 'Direkter Vergleich' }));
		expect(await screen.findByLabelText('Gegner')).toBeInTheDocument();
		expect(publicApi.listMannschaften).toHaveBeenCalledWith(5);
		expect(screen.getByRole('button', { name: 'Direkter Vergleich' })).toHaveClass('active');
	});

	it('switches to the Ergebnisprofil tab', async () => {
		(publicApi.getMannschaftDetail as ReturnType<typeof vi.fn>).mockResolvedValue(
			detail({ id: 5, league_id: 2, league_name: 'Liga A', season: '2025/2026' })
		);
		(publicApi.getTeamResultProfile as ReturnType<typeof vi.fn>).mockResolvedValue({
			team_id: 3,
			set_count: 0,
			enough_data: false,
			average: null,
			std_dev: null,
			variation_coefficient: null,
			rating: null,
			best: null,
			worst: null
		});
		render(Page);
		await userEvent.click(await screen.findByRole('button', { name: 'Ergebnisprofil' }));
		await waitFor(() => expect(publicApi.getTeamResultProfile).toHaveBeenCalledWith(3));
		expect(screen.getByRole('button', { name: 'Ergebnisprofil' })).toHaveClass('active');
	});

	it('switches to the Tabellenverlauf tab', async () => {
		(publicApi.getMannschaftDetail as ReturnType<typeof vi.fn>).mockResolvedValue(
			detail({ id: 5, league_id: 2, league_name: 'Liga A', season: '2025/2026' })
		);
		(publicApi.getTeamStandingsHistory as ReturnType<typeof vi.fn>).mockResolvedValue({
			team_id: 3,
			season: '2025/2026',
			team_count: 4,
			days: []
		});
		render(Page);
		await userEvent.click(await screen.findByRole('button', { name: 'Tabellenverlauf' }));
		await waitFor(() => expect(publicApi.getTeamStandingsHistory).toHaveBeenCalledWith(3));
		expect(screen.getByRole('button', { name: 'Tabellenverlauf' })).toHaveClass('active');
	});

	it('switches to the Knappe Ergebnisse and Comeback tabs', async () => {
		(publicApi.getMannschaftDetail as ReturnType<typeof vi.fn>).mockResolvedValue(
			detail({ id: 5, league_id: 2, league_name: 'Liga A', season: '2025/2026' })
		);
		const none = { total: 0, won: 0, drawn: 0, lost: 0, win_rate: null };
		(publicApi.getTeamCloseResults as ReturnType<typeof vi.fn>).mockResolvedValue({
			team_id: 3,
			set_rings: 2,
			match_set_points: 2,
			sets: none,
			matches: none
		});
		(publicApi.getTeamComeback as ReturnType<typeof vi.fn>).mockResolvedValue({
			team_id: 3,
			deficit: 4,
			deficits: { total: 0, turned: 0, drawn: 0, lost: 0, comeback_rate: null },
			lead_surrendered: { total: 0, surrendered: 0, rate: null },
			encounters: []
		});
		render(Page);
		await userEvent.click(await screen.findByRole('button', { name: 'Knappe Ergebnisse' }));
		await waitFor(() => expect(publicApi.getTeamCloseResults).toHaveBeenCalledWith(3, 2, 2));
		expect(screen.getByRole('button', { name: 'Knappe Ergebnisse' })).toHaveClass('active');
		await userEvent.click(screen.getByRole('button', { name: 'Comeback' }));
		await waitFor(() => expect(publicApi.getTeamComeback).toHaveBeenCalledWith(3, 4));
		expect(screen.getByRole('button', { name: 'Comeback' })).toHaveClass('active');
	});

	it('hides the statistics card without an event', async () => {
		(publicApi.getMannschaftDetail as ReturnType<typeof vi.fn>).mockResolvedValue(detail(null));
		render(Page);
		await waitFor(() => expect(publicApi.getMannschaftDetail).toHaveBeenCalled());
		await screen.findByText('Kader');
		expect(screen.queryByText('Statistiken')).not.toBeInTheDocument();
		expect(publicApi.getTeamRecord).not.toHaveBeenCalled();
	});
});
