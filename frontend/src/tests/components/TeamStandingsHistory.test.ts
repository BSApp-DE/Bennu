import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import TeamStandingsHistory from '$lib/components/TeamStandingsHistory.svelte';

const chartMock = vi.hoisted(() => ({ destroy: vi.fn(), ctor: vi.fn() }));
vi.mock('chart.js/auto', () => ({
	Chart: class {
		constructor(...args: unknown[]) {
			chartMock.ctor(...args);
		}
		destroy() {
			chartMock.destroy();
		}
	}
}));
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({ publicApi: { getTeamStandingsHistory: vi.fn() } }));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockGet = publicApi.getTeamStandingsHistory as ReturnType<typeof vi.fn>;

const enc = (over: Record<string, unknown> = {}) => ({
	round: 1,
	opponent_name: 'SV Gast 2',
	match_id: 100,
	set_points_for: 8,
	set_points_against: 2,
	match_points_for: 2,
	match_points_against: 0,
	outcome: 'W',
	...over
});

const day = (n: number, over: Record<string, unknown> = {}) => ({
	match_day_id: n * 10,
	day_number: n,
	date: `2026-10-0${n}`,
	rank: 1,
	match_points: 2,
	set_points_net: 6,
	has_advantage: false,
	day_match_points: 2,
	day_set_points_for: 8,
	day_set_points_against: 2,
	day_wins: 1,
	day_draws: 0,
	day_losses: 0,
	encounters: [enc()],
	...over
});

// Spieltag mit mehreren Begegnungen: 2 Siege, 1 Unentschieden, 1 Niederlage
const bigDay = day(2, {
	rank: 3,
	match_points: 7,
	set_points_net: -2,
	day_match_points: 5,
	day_set_points_for: 25,
	day_set_points_against: 15,
	day_wins: 2,
	day_draws: 1,
	day_losses: 1,
	encounters: [
		enc({ round: 1, match_id: 201, opponent_name: 'Alpha 2' }),
		enc({
			round: 2,
			match_id: 202,
			opponent_name: 'Beta',
			outcome: 'D',
			set_points_for: 5,
			set_points_against: 5
		}),
		enc({ round: 3, match_id: 203, opponent_name: 'Gamma' }),
		enc({
			round: 4,
			match_id: 204,
			opponent_name: 'Delta',
			outcome: 'L',
			set_points_for: 3,
			set_points_against: 7
		})
	]
});

function history(days: unknown[] = [day(1), bigDay]) {
	return { team_id: 3, season: '2026/2027', team_count: 6, days };
}

describe('TeamStandingsHistory', () => {
	beforeEach(() => vi.clearAllMocks());

	it('shows spinner, then chart with two datasets and one summary row per day', async () => {
		mockGet.mockResolvedValue(history());
		render(TeamStandingsHistory, { teamId: 3, leagueId: 2 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(
			await screen.findByRole('img', {
				name: 'Liniendiagramm: Tabellenplatz und Matchpunkte je Wettkampftag'
			})
		).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(3);
		expect(screen.getAllByRole('row')).toHaveLength(1 + 2); // Kopf + je Tag eine Zeile
		expect(screen.getByText('01.10.2026')).toBeInTheDocument();
		expect(screen.getByText('+6')).toBeInTheDocument();
		expect(screen.getByText('-2')).toBeInTheDocument();
		// Tagesbilanz über ALLE Begegnungen des Tages
		expect(screen.getByText('2 S', { selector: '.badge' })).toBeInTheDocument();
		expect(screen.getByText('+5 MP · 25:15')).toBeInTheDocument();
		await waitFor(() => expect(chartMock.ctor).toHaveBeenCalled());
		const cfg = chartMock.ctor.mock.calls[0][1];
		expect(cfg.data.datasets).toHaveLength(2);
		expect(cfg.options.scales.yRank.reverse).toBe(true);
		expect(cfg.options.scales.yRank.max).toBe(6);
	});

	it('expands a day to all its encounters with links and collapses again', async () => {
		mockGet.mockResolvedValue(history());
		render(TeamStandingsHistory, { teamId: 3, leagueId: 2 });
		await screen.findByRole('img');
		expect(screen.queryByRole('link', { name: 'Details' })).not.toBeInTheDocument();

		const toggle = screen.getByRole('button', { name: 'Begegnungen von Tag 2 anzeigen' });
		expect(toggle).toHaveAttribute('aria-expanded', 'false');
		await userEvent.click(toggle);
		expect(
			screen.getByRole('button', { name: 'Begegnungen von Tag 2 ausblenden' })
		).toHaveAttribute('aria-expanded', 'true');

		// alle vier Begegnungen des Tages, in Match-Reihenfolge
		const links = screen.getAllByRole('link', { name: 'Details' });
		expect(links.map((l) => l.getAttribute('href'))).toEqual([
			'/ligen/2/match/201',
			'/ligen/2/match/202',
			'/ligen/2/match/203',
			'/ligen/2/match/204'
		]);
		expect(screen.getByText('Match 4')).toBeInTheDocument();
		expect(screen.getByText('gegen Alpha 2')).toBeInTheDocument();
		expect(screen.getByText('gegen Delta')).toBeInTheDocument();
		expect(screen.getByText('5:5')).toBeInTheDocument();

		await userEvent.click(screen.getByRole('button', { name: 'Begegnungen von Tag 2 ausblenden' }));
		expect(screen.queryByRole('link', { name: 'Details' })).not.toBeInTheDocument();
	});

	it('shows star for advantage and "kein Spiel" without encounters', async () => {
		mockGet.mockResolvedValue(
			history([
				day(1, { has_advantage: true }),
				day(2, {
					encounters: [],
					day_match_points: 0,
					day_set_points_for: 0,
					day_set_points_against: 0,
					day_wins: 0,
					day_draws: 0,
					day_losses: 0
				})
			])
		);
		render(TeamStandingsHistory, { teamId: 3, leagueId: 2 });
		expect(await screen.findByText('kein Spiel')).toBeInTheDocument();
		expect(document.querySelector('[title="Stern (Vorteil bei Gleichstand)"]')).toBeTruthy();
	});

	it('shows empty state without scored days and creates no chart', async () => {
		mockGet.mockResolvedValue(history([]));
		render(TeamStandingsHistory, { teamId: 3, leagueId: 2 });
		expect(await screen.findByText('Noch keine gewerteten Wettkampftage.')).toBeInTheDocument();
		expect(chartMock.ctor).not.toHaveBeenCalled();
	});

	it('reloads when the team changes', async () => {
		mockGet.mockResolvedValue(history());
		const { rerender } = render(TeamStandingsHistory, { teamId: 3, leagueId: 2 });
		await screen.findByRole('img');
		await rerender({ teamId: 4, leagueId: 2 });
		await waitFor(() => expect(mockGet).toHaveBeenCalledWith(4));
		expect(mockGet).toHaveBeenCalledTimes(2);
	});

	it('reports errors via toast but stays silent on 404', async () => {
		const err = new Error('boom');
		mockGet.mockRejectedValue(err);
		const { unmount } = render(TeamStandingsHistory, { teamId: 3, leagueId: 2 });
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		unmount();
		vi.clearAllMocks();
		mockGet.mockRejectedValue({ status: 404 });
		render(TeamStandingsHistory, { teamId: 3, leagueId: 2 });
		expect(await screen.findByText('Noch keine gewerteten Wettkampftage.')).toBeInTheDocument();
		expect(toastFromError).not.toHaveBeenCalled();
	});
});
