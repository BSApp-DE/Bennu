import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import TeamCloseResults from '$lib/components/TeamCloseResults.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({ publicApi: { getTeamCloseResults: vi.fn() } }));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockGet = publicApi.getTeamCloseResults as ReturnType<typeof vi.fn>;

const count = (won: number, drawn: number, lost: number) => {
	const total = won + drawn + lost;
	return {
		total,
		won,
		drawn,
		lost,
		win_rate: total ? Math.round((won / total) * 1000) / 10 : null
	};
};

function result(over: Record<string, unknown> = {}) {
	return {
		team_id: 3,
		set_rings: 2,
		match_set_points: 2,
		sets: count(6, 2, 4),
		matches: count(3, 1, 1),
		...over
	};
}

describe('TeamCloseResults', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockGet.mockResolvedValue(result());
	});

	it('loads with the default thresholds and shows both cards', async () => {
		render(TeamCloseResults, { teamId: 3 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(await screen.findByText('Knappe Sätze')).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(3, 2, 2);
		expect(screen.getByText('Knappe Matches')).toBeInTheDocument();
		expect(screen.getByText('Gewonnen: 6')).toBeInTheDocument();
		expect(screen.getByText('Unentschieden: 2')).toBeInTheDocument();
		expect(screen.getByText('Verloren: 4')).toBeInTheDocument();
		expect(screen.getByText('Gewonnen: 3')).toBeInTheDocument();
		expect(screen.getByText(/12 gewertet · 50.0 % gewonnen/)).toBeInTheDocument();
		expect(screen.getByText(/5 gewertet · 60.0 % gewonnen/)).toBeInTheDocument();
		expect(screen.getByText(/Ein Satz ist knapp/)).toBeInTheDocument();
		expect(screen.getByText(/Ein Match ist knapp/)).toBeInTheDocument();
	});

	it('offers the allowed thresholds', async () => {
		render(TeamCloseResults, { teamId: 3 });
		const rings = (await screen.findByLabelText(/Knapper Satz/)) as HTMLSelectElement;
		const points = screen.getByLabelText(/Knappes Match/) as HTMLSelectElement;
		expect([...rings.options].map((o) => o.value)).toEqual(['1', '2', '3', '5']);
		expect([...points.options].map((o) => o.value)).toEqual(['2', '4']);
		expect(rings.value).toBe('2');
		expect(points.value).toBe('2');
	});

	it('reloads when a threshold changes', async () => {
		render(TeamCloseResults, { teamId: 3 });
		await userEvent.selectOptions(await screen.findByLabelText(/Knapper Satz/), '5');
		await waitFor(() => expect(mockGet).toHaveBeenCalledWith(3, 5, 2));
		await userEvent.selectOptions(screen.getByLabelText(/Knappes Match/), '4');
		await waitFor(() => expect(mockGet).toHaveBeenCalledWith(3, 5, 4));
		expect(mockGet).toHaveBeenCalledTimes(3);
	});

	it('hides the quota when it is null', async () => {
		mockGet.mockResolvedValue(result({ sets: count(0, 0, 0), matches: count(1, 0, 0) }));
		render(TeamCloseResults, { teamId: 3 });
		await screen.findByText('Knappe Matches');
		expect(screen.getAllByText(/gewonnen$/)).toHaveLength(1);
	});

	it('shows empty state without close results but keeps the selects', async () => {
		mockGet.mockResolvedValue(result({ sets: count(0, 0, 0), matches: count(0, 0, 0) }));
		render(TeamCloseResults, { teamId: 3 });
		expect(
			await screen.findByText('Noch keine knappen Ergebnisse mit diesen Schwellen.')
		).toBeInTheDocument();
		expect(screen.getByLabelText(/Knapper Satz/)).toBeInTheDocument();
	});

	it('reports errors via toast but stays silent on 404', async () => {
		const err = new Error('boom');
		mockGet.mockRejectedValue(err);
		const { unmount } = render(TeamCloseResults, { teamId: 3 });
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		unmount();
		vi.clearAllMocks();
		mockGet.mockRejectedValue({ status: 404 });
		render(TeamCloseResults, { teamId: 3 });
		expect(
			await screen.findByText('Noch keine knappen Ergebnisse mit diesen Schwellen.')
		).toBeInTheDocument();
		expect(toastFromError).not.toHaveBeenCalled();
	});
});
