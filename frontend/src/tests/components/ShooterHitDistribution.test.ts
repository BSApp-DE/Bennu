import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ShooterHitDistribution from '$lib/components/ShooterHitDistribution.svelte';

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
	publicApi: { getShooterHitDistribution: vi.fn() }
}));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockGet = publicApi.getShooterHitDistribution as ReturnType<typeof vi.fn>;

function dist(counts: Record<number, number>, eventId: number | null = 5) {
	const total = Object.values(counts).reduce((a, b) => a + b, 0);
	return {
		event_id: eventId,
		arrow_count: total,
		distribution: Array.from({ length: 11 }, (_, ring) => ({
			ring,
			count: counts[ring] ?? 0,
			share: total ? Math.round(((counts[ring] ?? 0) / total) * 1000) / 10 : 0
		}))
	};
}

describe('ShooterHitDistribution', () => {
	beforeEach(() => vi.clearAllMocks());

	it('shows spinner, then chart and table', async () => {
		mockGet.mockResolvedValue(dist({ 10: 2, 9: 2 }));
		render(ShooterHitDistribution, { memberId: 7, eventId: 5 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(mockGet).toHaveBeenCalledWith(7, 5);
		expect(
			screen.getByRole('img', { name: 'Trefferverteilung nach Ringzahl' })
		).toBeInTheDocument();
		expect(screen.getByText('4 Pfeile gewertet')).toBeInTheDocument();
		// Liniendiagramm von Ring 10 bis 0, monotone Interpolation, keine Legende
		expect(screen.queryAllByRole('listitem')).toHaveLength(0);
		expect(chartMock.ctor).toHaveBeenCalled();
		const cfg = chartMock.ctor.mock.calls[0][1];
		expect(cfg.type).toBe('line');
		expect(cfg.data.labels).toEqual(['10', '9', '8', '7', '6', '5', '4', '3', '2', '1', '0']);
		expect(cfg.data.datasets[0].cubicInterpolationMode).toBe('monotone');
	});

	it('shows empty state without arrows', async () => {
		mockGet.mockResolvedValue(dist({}));
		render(ShooterHitDistribution, { memberId: 7, eventId: null });
		expect(await screen.findByText('Noch keine Pfeilwerte.')).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(7, null);
		expect(screen.queryByRole('listitem')).not.toBeInTheDocument();
	});

	it('reloads when the season changes', async () => {
		mockGet.mockResolvedValue(dist({ 10: 1 }));
		const { rerender } = render(ShooterHitDistribution, { memberId: 7, eventId: 5 });
		await screen.findByRole('img');
		await rerender({ memberId: 7, eventId: 6 });
		await waitFor(() => expect(mockGet).toHaveBeenCalledWith(7, 6));
		expect(mockGet).toHaveBeenCalledTimes(2);
	});

	it('reports errors via toast', async () => {
		const err = new Error('boom');
		mockGet.mockRejectedValue(err);
		render(ShooterHitDistribution, { memberId: 7, eventId: 5 });
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		expect(screen.getByText('Noch keine Pfeilwerte.')).toBeInTheDocument();
	});
});
