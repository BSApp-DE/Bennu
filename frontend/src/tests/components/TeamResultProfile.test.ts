import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import TeamResultProfile from '$lib/components/TeamResultProfile.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({ publicApi: { getTeamResultProfile: vi.fn() } }));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockGet = publicApi.getTeamResultProfile as ReturnType<typeof vi.fn>;

const setRes = (over: Record<string, unknown> = {}) => ({
	rings: 42,
	set_number: 2,
	match_day_id: 10,
	match_day_number: 3,
	date: '2026-10-03',
	opponent_name: 'SV Gast 2',
	match_id: 100,
	...over
});

function profile(over: Record<string, unknown> = {}) {
	return {
		team_id: 3,
		set_count: 15,
		enough_data: true,
		average: 38.5,
		std_dev: 2.25,
		variation_coefficient: 5.8,
		rating: 'very_consistent',
		best: setRes(),
		worst: setRes({
			rings: 30,
			set_number: 5,
			match_day_number: 1,
			match_id: 200,
			opponent_name: null
		}),
		...over
	};
}

describe('TeamResultProfile', () => {
	beforeEach(() => vi.clearAllMocks());

	it('shows spinner, then figures, rating and best/worst with match links', async () => {
		mockGet.mockResolvedValue(profile());
		render(TeamResultProfile, { teamId: 3, leagueId: 2 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(await screen.findByText('38.50')).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(3);
		expect(screen.getByText('2.25')).toBeInTheDocument();
		expect(screen.getByText('5.8 %')).toBeInTheDocument();
		expect(screen.getByText('Sehr konstant')).toBeInTheDocument();
		expect(screen.getByText('15 Sätze gewertet')).toBeInTheDocument();
		expect(screen.getByText('42 Ringe')).toBeInTheDocument();
		expect(screen.getByText('30 Ringe')).toBeInTheDocument();
		expect(screen.getByText('gegen SV Gast 2')).toBeInTheDocument();
		expect(screen.getByText(/Satz 2 · Tag 3/)).toBeInTheDocument();
		const links = screen.getAllByRole('link', { name: 'Zur Begegnung' });
		expect(links.map((l) => l.getAttribute('href'))).toEqual([
			'/ligen/2/match/100',
			'/ligen/2/match/200'
		]);
		expect(screen.queryByText(/Zu wenig Daten/)).not.toBeInTheDocument();
	});

	it.each([
		['consistent', 'Konstant', 'bg-primary'],
		['fluctuating', 'Schwankend', 'bg-warning'],
		['very_consistent', 'Sehr konstant', 'bg-success']
	])('renders rating %s', async (rating, label, cls) => {
		mockGet.mockResolvedValue(profile({ rating }));
		render(TeamResultProfile, { teamId: 3, leagueId: 2 });
		expect((await screen.findByText(label)).className).toContain(cls);
	});

	it('shows info alert and no rating with too little data', async () => {
		mockGet.mockResolvedValue(profile({ set_count: 4, enough_data: false, rating: null }));
		render(TeamResultProfile, { teamId: 3, leagueId: 2 });
		expect(await screen.findByText('Zu wenig Daten (mindestens 10 Sätze)')).toBeInTheDocument();
		expect(screen.queryByText('Einstufung')).not.toBeInTheDocument();
	});

	it('shows dash when variation coefficient is missing', async () => {
		mockGet.mockResolvedValue(profile({ variation_coefficient: null, rating: null }));
		render(TeamResultProfile, { teamId: 3, leagueId: 2 });
		await screen.findByText('Variationskoeffizient');
		expect(screen.getByText('–')).toBeInTheDocument();
	});

	it('shows empty state without sets', async () => {
		mockGet.mockResolvedValue(
			profile({
				set_count: 0,
				enough_data: false,
				average: null,
				std_dev: null,
				variation_coefficient: null,
				rating: null,
				best: null,
				worst: null
			})
		);
		render(TeamResultProfile, { teamId: 3, leagueId: 2 });
		expect(await screen.findByText('Noch keine gewerteten Begegnungen.')).toBeInTheDocument();
	});

	it('reports errors via toast but stays silent on 404', async () => {
		const err = new Error('boom');
		mockGet.mockRejectedValue(err);
		const { unmount } = render(TeamResultProfile, { teamId: 3, leagueId: 2 });
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		unmount();
		vi.clearAllMocks();
		mockGet.mockRejectedValue({ status: 404 });
		render(TeamResultProfile, { teamId: 3, leagueId: 2 });
		expect(await screen.findByText('Noch keine gewerteten Begegnungen.')).toBeInTheDocument();
		expect(toastFromError).not.toHaveBeenCalled();
	});
});
