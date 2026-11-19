import { render, screen, waitFor } from '@testing-library/svelte';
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

const result = (over: Record<string, unknown> = {}) => ({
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
	result: result(),
	...over
});

function history(
	days: unknown[] = [
		day(1),
		day(2, {
			rank: 3,
			match_points: 2,
			set_points_net: -2,
			result: result({ outcome: 'L', match_id: 200, set_points_for: 3, set_points_against: 7 })
		})
	]
) {
	return { team_id: 3, season: '2026/2027', team_count: 6, days };
}

describe('TeamStandingsHistory', () => {
	beforeEach(() => vi.clearAllMocks());

	it('shows spinner, then chart with two datasets and the day table', async () => {
		mockGet.mockResolvedValue(history());
		render(TeamStandingsHistory, { teamId: 3, leagueId: 2 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(
			await screen.findByRole('img', {
				name: 'Liniendiagramm: Tabellenplatz und Matchpunkte je Wettkampftag'
			})
		).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(3);
		expect(screen.getAllByRole('row')).toHaveLength(1 + 2);
		expect(screen.getByText('01.10.2026')).toBeInTheDocument();
		expect(screen.getByText('+6')).toBeInTheDocument();
		expect(screen.getByText('-2')).toBeInTheDocument();
		expect(screen.getByText('8:2')).toBeInTheDocument();
		expect(screen.getByText('S').className).toContain('bg-success');
		expect(screen.getByText('N').className).toContain('bg-danger');
		expect(screen.getAllByText('gegen SV Gast 2')).toHaveLength(2);
		const links = screen.getAllByRole('link', { name: 'Details' });
		expect(links.map((l) => l.getAttribute('href'))).toEqual([
			'/ligen/2/match/100',
			'/ligen/2/match/200'
		]);
		await waitFor(() => expect(chartMock.ctor).toHaveBeenCalled());
		const cfg = chartMock.ctor.mock.calls[0][1];
		expect(cfg.data.datasets).toHaveLength(2);
		expect(cfg.options.scales.yRank.reverse).toBe(true);
		expect(cfg.options.scales.yRank.max).toBe(6);
	});

	it('shows draw badge, star for advantage and "kein Spiel" without encounter', async () => {
		mockGet.mockResolvedValue(
			history([
				day(1, { has_advantage: true, result: result({ outcome: 'D' }) }),
				day(2, { result: null })
			])
		);
		render(TeamStandingsHistory, { teamId: 3, leagueId: 2 });
		expect((await screen.findByText('U')).className).toContain('bg-secondary');
		expect(screen.getByText('kein Spiel')).toBeInTheDocument();
		expect(document.querySelector('[title="Stern (Vorteil bei Gleichstand)"]')).toBeTruthy();
		expect(screen.getAllByRole('link', { name: 'Details' })).toHaveLength(1);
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
