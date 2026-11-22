import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import TeamComeback from '$lib/components/TeamComeback.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({ publicApi: { getTeamComeback: vi.fn() } }));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockGet = publicApi.getTeamComeback as ReturnType<typeof vi.fn>;

const enc = (over: Record<string, unknown> = {}) => ({
	match_id: 100,
	match_day_id: 10,
	match_day_number: 3,
	date: '2026-10-03',
	opponent_name: 'SV Gast 2',
	type: 'deficit',
	progression: [
		[0, 2],
		[0, 4],
		[2, 4],
		[4, 4],
		[5, 5]
	],
	outcome: 'D',
	...over
});

function comeback(over: Record<string, unknown> = {}) {
	return {
		team_id: 3,
		deficit: 4,
		deficits: { total: 4, turned: 2, drawn: 1, lost: 1, comeback_rate: 50 },
		lead_surrendered: { total: 3, surrendered: 1, rate: 33.3 },
		encounters: [
			enc(),
			enc({
				match_id: 200,
				match_day_number: 4,
				date: '2026-10-10',
				type: 'lead',
				opponent_name: null,
				progression: [
					[2, 0],
					[4, 0],
					[4, 2]
				],
				outcome: 'W'
			})
		],
		...over
	};
}

describe('TeamComeback', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockGet.mockResolvedValue(comeback());
	});

	it('loads with default threshold 4 and shows cards and table', async () => {
		render(TeamComeback, { teamId: 3, leagueId: 2 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(await screen.findByText('Gedreht: 2')).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(3, 4);
		expect(screen.getByText('Unentschieden: 1')).toBeInTheDocument();
		expect(screen.getByText('Verloren: 1')).toBeInTheDocument();
		expect(
			screen.getByText(/4 Matches mit Rückstand · Comeback-Quote: 50.0 %/)
		).toBeInTheDocument();
		expect(screen.getByText('1 von 3')).toBeInTheDocument();
		expect(screen.getByText('33.3 % der Matches mit Vorsprung nicht gewonnen')).toBeInTheDocument();
		expect(screen.getAllByRole('row')).toHaveLength(1 + 2);
		expect(screen.getByText('03.10.2026')).toBeInTheDocument();
		expect(screen.getByText('SV Gast 2')).toBeInTheDocument();
		expect(screen.getByText('0:2 → 0:4 → 2:4 → 4:4 → 5:5')).toBeInTheDocument();
		expect(screen.getByText('Rückstand')).toBeInTheDocument();
		expect(screen.getByText('Vorsprung')).toBeInTheDocument();
		expect(screen.getByText('U').className).toContain('bg-secondary');
		expect(screen.getByText('S').className).toContain('bg-success');
		const links = screen.getAllByRole('link', { name: 'Details' });
		expect(links.map((l) => l.getAttribute('href'))).toEqual([
			'/ligen/2/match/100',
			'/ligen/2/match/200'
		]);
		expect(screen.getByText(/Der Satzverlauf zeigt/)).toBeInTheDocument();
	});

	it('offers thresholds 2 and 4 with 4 preselected and reloads on change', async () => {
		render(TeamComeback, { teamId: 3, leagueId: 2 });
		const select = (await screen.findByLabelText(/Rückstand \/ Vorsprung/)) as HTMLSelectElement;
		expect([...select.options].map((o) => o.value)).toEqual(['2', '4']);
		expect(select.value).toBe('4');
		await userEvent.selectOptions(select, '2');
		await waitFor(() => expect(mockGet).toHaveBeenCalledWith(3, 2));
		expect(mockGet).toHaveBeenCalledTimes(2);
	});

	it('handles no leads and hides null quotas', async () => {
		mockGet.mockResolvedValue(
			comeback({
				deficits: { total: 1, turned: 1, drawn: 0, lost: 0, comeback_rate: null },
				lead_surrendered: { total: 0, surrendered: 0, rate: null },
				encounters: [enc({ outcome: 'W' })]
			})
		);
		render(TeamComeback, { teamId: 3, leagueId: 2 });
		expect(await screen.findByText('Kein Match mit diesem Vorsprung.')).toBeInTheDocument();
		expect(screen.queryByText(/Comeback-Quote/)).not.toBeInTheDocument();
	});

	it('shows empty state without any deficit or lead but keeps the select', async () => {
		mockGet.mockResolvedValue(
			comeback({
				deficits: { total: 0, turned: 0, drawn: 0, lost: 0, comeback_rate: null },
				lead_surrendered: { total: 0, surrendered: 0, rate: null },
				encounters: []
			})
		);
		render(TeamComeback, { teamId: 3, leagueId: 2 });
		expect(
			await screen.findByText('Keine Begegnung mit diesem Rückstand oder Vorsprung.')
		).toBeInTheDocument();
		expect(screen.getByLabelText(/Rückstand \/ Vorsprung/)).toBeInTheDocument();
		expect(screen.queryByRole('table')).not.toBeInTheDocument();
	});

	it('reports errors via toast but stays silent on 404', async () => {
		const err = new Error('boom');
		mockGet.mockRejectedValue(err);
		const { unmount } = render(TeamComeback, { teamId: 3, leagueId: 2 });
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		unmount();
		vi.clearAllMocks();
		mockGet.mockRejectedValue({ status: 404 });
		render(TeamComeback, { teamId: 3, leagueId: 2 });
		expect(
			await screen.findByText('Keine Begegnung mit diesem Rückstand oder Vorsprung.')
		).toBeInTheDocument();
		expect(toastFromError).not.toHaveBeenCalled();
	});
});
