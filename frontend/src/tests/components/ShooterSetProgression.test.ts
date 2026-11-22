import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ShooterSetProgression from '$lib/components/ShooterSetProgression.svelte';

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
vi.mock('$lib/api/public', () => ({ publicApi: { getShooterSetProgression: vi.fn() } }));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockGet = publicApi.getShooterSetProgression as ReturnType<typeof vi.fn>;

const entry = (n: number, count: number, avg: number | null) => ({
	set_number: n,
	pass_count: count,
	average: avg
});

function progression(over: Record<string, unknown> = {}) {
	return {
		event_id: 5,
		overall_average: 8.25,
		sets: [
			entry(1, 10, 8.5),
			entry(2, 10, 8.4),
			entry(3, 10, 8.0),
			entry(4, 4, 7.75),
			entry(5, 0, null)
		],
		...over
	};
}

describe('ShooterSetProgression', () => {
	beforeEach(() => vi.clearAllMocks());

	it('shows spinner, then chart, table with sample sizes and note', async () => {
		mockGet.mockResolvedValue(progression());
		render(ShooterSetProgression, { memberId: 7, eventId: 5 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(
			await screen.findByRole('img', { name: 'Liniendiagramm: Schnitt je Pfeil nach Satz' })
		).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(7, 5);
		expect(screen.getAllByRole('row')).toHaveLength(1 + 5 + 1); // Kopf + 5 Sätze + Gesamt
		expect(screen.getByText('8.50')).toBeInTheDocument();
		expect(screen.getByText('7.75')).toBeInTheDocument();
		expect(screen.getByText('8.25')).toBeInTheDocument(); // Gesamtschnitt
		expect(screen.getByText('–')).toBeInTheDocument(); // Satz 5 ohne Passen
		expect(screen.getByText(/Satz 4 und 5 werden nur in knappen Matches/)).toBeInTheDocument();
		await waitFor(() => expect(chartMock.ctor).toHaveBeenCalled());
		// 2 Datensätze: Schnitt je Satz + Gesamtschnitt-Referenzlinie
		expect(chartMock.ctor.mock.calls[0][1].data.datasets).toHaveLength(2);
	});

	it('shows empty state without data', async () => {
		mockGet.mockResolvedValue(
			progression({
				overall_average: null,
				sets: [1, 2, 3, 4, 5].map((n) => entry(n, 0, null))
			})
		);
		render(ShooterSetProgression, { memberId: 7, eventId: null });
		expect(await screen.findByText('Noch keine Pfeilwerte.')).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(7, null);
		expect(chartMock.ctor).not.toHaveBeenCalled();
	});

	it('reloads when the season changes', async () => {
		mockGet.mockResolvedValue(progression());
		const { rerender } = render(ShooterSetProgression, { memberId: 7, eventId: 5 });
		await screen.findByRole('img');
		await rerender({ memberId: 7, eventId: 6 });
		await waitFor(() => expect(mockGet).toHaveBeenCalledWith(7, 6));
		expect(mockGet).toHaveBeenCalledTimes(2);
	});

	it('reports errors via toast', async () => {
		const err = new Error('boom');
		mockGet.mockRejectedValue(err);
		render(ShooterSetProgression, { memberId: 7, eventId: 5 });
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		expect(screen.getByText('Noch keine Pfeilwerte.')).toBeInTheDocument();
	});
});
