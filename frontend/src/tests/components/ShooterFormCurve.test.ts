import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ShooterFormCurve from '$lib/components/ShooterFormCurve.svelte';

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
vi.mock('$lib/api/public', () => ({
	publicApi: { getShooterFormCurve: vi.fn() }
}));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockGet = publicApi.getShooterFormCurve as ReturnType<typeof vi.fn>;

const day = (n: number, avg: number, mov: number, passes = 5) => ({
	match_day_id: n * 10,
	day_number: n,
	date: `2026-10-0${n}`,
	pass_count: passes,
	average: avg,
	moving_average: mov
});

function curve(days = [day(1, 8, 8), day(2, 6, 7)]) {
	return { event_id: 5, season: '2026/2027', season_average: 7, days };
}

describe('ShooterFormCurve', () => {
	beforeEach(() => vi.clearAllMocks());

	it('shows spinner, then chart and table', async () => {
		mockGet.mockResolvedValue(curve());
		render(ShooterFormCurve, { memberId: 7, eventId: 5 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(
			await screen.findByRole('img', { name: 'Liniendiagramm: Schnitt je Wettkampftag' })
		).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(7, 5);
		expect(screen.getAllByText('8.00')).toHaveLength(2); // Tages- + gleitender Schnitt Tag 1
		expect(screen.getAllByText('6.00')).toHaveLength(1);
		expect(screen.getAllByText('7.00')).toHaveLength(2); // gleitend Tag 2 + Saisonschnitt
		expect(screen.getByText('01.10.2026')).toBeInTheDocument();
		await waitFor(() => expect(chartMock.ctor).toHaveBeenCalled());
		// 3 Datensätze: Tagesschnitt, gleitend, Saisonschnitt
		expect(chartMock.ctor.mock.calls[0][1].data.datasets).toHaveLength(3);
	});

	it('handles a single day', async () => {
		mockGet.mockResolvedValue(curve([day(1, 9, 9)]));
		render(ShooterFormCurve, { memberId: 7, eventId: 5 });
		expect(await screen.findAllByRole('row')).toHaveLength(3); // Kopf + 1 Tag + Saisonschnitt
	});

	it('shows hint and does not call the API for all seasons', () => {
		render(ShooterFormCurve, { memberId: 7, eventId: null });
		expect(
			screen.getByText(
				'Die Formkurve gilt für genau eine Saison. Bitte wähle oben eine Saison aus.'
			)
		).toBeInTheDocument();
		expect(mockGet).not.toHaveBeenCalled();
	});

	it('shows empty state without days', async () => {
		mockGet.mockResolvedValue(curve([]));
		render(ShooterFormCurve, { memberId: 7, eventId: 5 });
		expect(await screen.findByText('Noch keine Pfeilwerte in dieser Saison.')).toBeInTheDocument();
		expect(chartMock.ctor).not.toHaveBeenCalled();
	});

	it('reloads when the season changes and stops calling for all seasons', async () => {
		mockGet.mockResolvedValue(curve());
		const { rerender } = render(ShooterFormCurve, { memberId: 7, eventId: 5 });
		await screen.findByRole('img');
		await rerender({ memberId: 7, eventId: 6 });
		await waitFor(() => expect(mockGet).toHaveBeenCalledWith(7, 6));
		await rerender({ memberId: 7, eventId: null });
		expect(await screen.findByText(/Bitte wähle oben eine Saison aus/)).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledTimes(2);
	});

	it('reports errors via toast', async () => {
		const err = new Error('boom');
		mockGet.mockRejectedValue(err);
		render(ShooterFormCurve, { memberId: 7, eventId: 5 });
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		expect(screen.getByText('Noch keine Pfeilwerte in dieser Saison.')).toBeInTheDocument();
	});
});
