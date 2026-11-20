import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import TeamForecast from '$lib/components/TeamForecast.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({ publicApi: { getTeamForecast: vi.fn() } }));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockGet = publicApi.getTeamForecast as ReturnType<typeof vi.fn>;

const forecast = (over: Record<string, unknown> = {}) => ({
	team_id: 3,
	opponent_id: 4,
	enough_data: true,
	set_counts: { team: 12, opponent: 15 },
	chances: { win: 55.5, draw: 14.5, loss: 30.0 },
	expected_set_points: { team: 4.2, opponent: 3.1 },
	knockout_mode: false,
	...over
});

const props = { teamId: 3, opponentId: 4, teamName: 'BSC', opponentName: 'SV Gast' };

describe('TeamForecast', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockGet.mockResolvedValue(forecast());
	});

	it('shows chances as text, expected set points and the estimate note', async () => {
		render(TeamForecast, props);
		expect(await screen.findByText(/Sieg BSC 55,5 %/)).toBeInTheDocument();
		expect(screen.getByText(/Unentschieden 14,5 %/)).toBeInTheDocument();
		expect(screen.getByText(/Niederlage BSC 30,0 %/)).toBeInTheDocument();
		expect(screen.getByText('4,2 : 3,1')).toBeInTheDocument();
		expect(screen.getByText(/Schätzung aus den bisherigen Satzergebnissen/)).toBeInTheDocument();
		expect(screen.getByText(/BSC: 12 Sätze, SV Gast: 15 Sätze/)).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(3, 4);
	});

	it('requests the forecast once per pairing', async () => {
		render(TeamForecast, props);
		await screen.findByText(/Sieg BSC/);
		expect(mockGet).toHaveBeenCalledTimes(1);
	});

	it('shows an info alert when there is too little data', async () => {
		mockGet.mockResolvedValue(
			forecast({
				enough_data: false,
				chances: null,
				expected_set_points: null,
				set_counts: { team: 4, opponent: 9 }
			})
		);
		render(TeamForecast, props);
		expect(await screen.findByText(/Zu wenig Daten für eine Prognose/)).toBeInTheDocument();
		expect(screen.getByText(/mindestens 10 Sätze je Team/)).toBeInTheDocument();
		expect(screen.queryByText(/Erwartete Satzpunkte/)).not.toBeInTheDocument();
	});

	it('explains the shoot-off split in knockout mode', async () => {
		mockGet.mockResolvedValue(
			forecast({ knockout_mode: true, chances: { win: 60, draw: 0, loss: 40 } })
		);
		render(TeamForecast, props);
		expect(await screen.findByText(/entscheidet bei Gleichstand das Stechen/)).toBeInTheDocument();
		expect(screen.queryByText(/Unentschieden 0,0 %/)).not.toBeInTheDocument();
	});

	it('is neutral in the match context: both teams named, no loss wording', async () => {
		render(TeamForecast, { ...props, matchContext: true });
		expect(await screen.findByText(/Sieg BSC 55,5 %/)).toBeInTheDocument();
		expect(screen.getByText(/Sieg SV Gast 30,0 %/)).toBeInTheDocument();
		expect(screen.queryByText(/Niederlage/)).not.toBeInTheDocument();
		expect(document.querySelector('.bg-success, .bg-danger')).toBeNull();
	});

	it('adds the match context note', async () => {
		render(TeamForecast, { ...props, matchContext: true });
		expect(await screen.findByText(/auch die dieser Begegnung/)).toBeInTheDocument();
	});

	it('reports API errors via toast', async () => {
		const err = new Error('boom');
		mockGet.mockRejectedValue(err);
		render(TeamForecast, props);
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		expect(screen.queryByText(/Sieg BSC/)).not.toBeInTheDocument();
	});
});
