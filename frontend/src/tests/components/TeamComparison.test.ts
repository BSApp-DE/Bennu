import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import TeamComparison from '$lib/components/TeamComparison.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		listMannschaften: vi.fn(),
		getTeamComparison: vi.fn(),
		getTeamForecast: vi.fn(() => new Promise(() => {}))
	}
}));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockList = publicApi.listMannschaften as ReturnType<typeof vi.fn>;
const mockCmp = publicApi.getTeamComparison as ReturnType<typeof vi.fn>;

const TEAMS = [
	{ id: 3, name: 'BSC 1' },
	{ id: 4, name: 'SV Gast 2' },
	{ id: 5, name: 'TV Dritt 1' }
];

const enc = (over: Record<string, unknown> = {}) => ({
	match_id: 100,
	match_day_id: 10,
	match_day_number: 1,
	date: '2026-10-03',
	set_points_for: 8,
	set_points_against: 2,
	match_points_for: 2,
	match_points_against: 0,
	...over
});

const cmp = (encounters: unknown[], over: Record<string, unknown> = {}) => ({
	team: { id: 3, name: 'BSC' },
	opponent: { id: 4, name: 'SV Gast 2' },
	wins: 1,
	draws: 0,
	losses: 1,
	set_points_for: 10,
	set_points_against: 10,
	encounters,
	...over
});

const props = { teamId: 3, eventId: 5, leagueId: 2 };

describe('TeamComparison', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockList.mockResolvedValue(TEAMS);
	});

	it('lists opponents without the team itself and asks to choose', async () => {
		render(TeamComparison, props);
		expect(await screen.findByLabelText('Gegner')).toBeInTheDocument();
		expect(mockList).toHaveBeenCalledWith(5);
		expect(screen.getByRole('option', { name: 'SV Gast 2' })).toBeInTheDocument();
		expect(screen.getByRole('option', { name: 'TV Dritt 1' })).toBeInTheDocument();
		expect(screen.queryByRole('option', { name: 'BSC 1' })).not.toBeInTheDocument();
		expect(screen.getByText(/Wähle einen Gegner aus dieser Saison/)).toBeInTheDocument();
		expect(mockCmp).not.toHaveBeenCalled();
	});

	it('loads and shows balance and encounter table with match link', async () => {
		mockCmp.mockResolvedValue(
			cmp([
				enc(),
				enc({
					match_id: 200,
					match_day_number: 2,
					date: '2026-10-10',
					set_points_for: 2,
					set_points_against: 8,
					match_points_for: 0,
					match_points_against: 2
				})
			])
		);
		render(TeamComparison, props);
		await userEvent.selectOptions(await screen.findByLabelText('Gegner'), '4');
		expect(await screen.findByText('Siege: 1')).toBeInTheDocument();
		expect(mockCmp).toHaveBeenCalledWith(3, 4);
		expect(screen.getByText('Niederlagen: 1')).toBeInTheDocument();
		expect(screen.getByText('03.10.2026')).toBeInTheDocument();
		expect(screen.getByText('8:2')).toBeInTheDocument();
		expect(screen.getByText('2:0')).toBeInTheDocument();
		const links = screen.getAllByRole('link', { name: 'Details' });
		expect(links.map((l) => l.getAttribute('href'))).toEqual([
			'/ligen/2/match/100',
			'/ligen/2/match/200'
		]);
	});

	it('shows unplayed encounter without link and with dashes', async () => {
		mockCmp.mockResolvedValue(
			cmp([
				enc({
					set_points_for: null,
					set_points_against: null,
					match_points_for: null,
					match_points_against: null
				})
			])
		);
		render(TeamComparison, props);
		await userEvent.selectOptions(await screen.findByLabelText('Gegner'), '4');
		expect(await screen.findByText('Noch nicht gespielt')).toBeInTheDocument();
		expect(screen.queryByRole('link', { name: 'Details' })).not.toBeInTheDocument();
		expect(screen.getAllByText('–').length).toBeGreaterThanOrEqual(2);
	});

	it('shows info text without common encounter', async () => {
		mockCmp.mockResolvedValue(
			cmp([], { wins: 0, losses: 0, set_points_for: 0, set_points_against: 0 })
		);
		render(TeamComparison, props);
		await userEvent.selectOptions(await screen.findByLabelText('Gegner'), '4');
		expect(
			await screen.findByText(
				'BSC und SV Gast 2 sind in dieser Saison noch nicht aufeinandergetroffen.'
			)
		).toBeInTheDocument();
	});

	it('preselects the opponent from the deep link', async () => {
		mockCmp.mockResolvedValue(cmp([enc()]));
		render(TeamComparison, { ...props, initialOpponentId: 4 });
		await waitFor(() => expect(mockCmp).toHaveBeenCalledWith(3, 4));
		expect((await screen.findByLabelText('Gegner')) as HTMLSelectElement).toHaveValue('4');
	});

	it('ignores a deep-link opponent that is not in the season', async () => {
		render(TeamComparison, { ...props, initialOpponentId: 99 });
		await screen.findByLabelText('Gegner');
		expect(mockCmp).not.toHaveBeenCalled();
	});

	it('shows hint when there are no other teams', async () => {
		mockList.mockResolvedValue([{ id: 3, name: 'BSC 1' }]);
		render(TeamComparison, props);
		expect(
			await screen.findByText('In dieser Saison gibt es keine weiteren Mannschaften.')
		).toBeInTheDocument();
	});

	it('reports comparison errors via toast', async () => {
		const err = new Error('boom');
		mockCmp.mockRejectedValue(err);
		render(TeamComparison, props);
		await userEvent.selectOptions(await screen.findByLabelText('Gegner'), '4');
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
	});
});
