import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ShooterConsistency from '$lib/components/ShooterConsistency.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: { getShooterConsistency: vi.fn() }
}));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockGet = publicApi.getShooterConsistency as ReturnType<typeof vi.fn>;

function cons(over: Record<string, unknown> = {}) {
	return {
		event_id: 5,
		pass_count: 12,
		enough_data: true,
		set: { average: 15, std_dev: 2.5, min: 10, max: 20, median: 15 },
		arrow: { average: 7.5, std_dev: 1.25 },
		variation_coefficient: 16.7,
		rating: 'very_consistent',
		...over
	};
}

describe('ShooterConsistency', () => {
	beforeEach(() => vi.clearAllMocks());

	it('shows spinner, then key figures and rating', async () => {
		mockGet.mockResolvedValue(cons());
		render(ShooterConsistency, { memberId: 7, eventId: 5 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(await screen.findByText('15.00')).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(7, 5);
		expect(screen.getByText('2.50')).toBeInTheDocument();
		expect(screen.getByText('1.25')).toBeInTheDocument();
		expect(screen.getByText('16.7 %')).toBeInTheDocument();
		expect(screen.getByText('Sehr konstant')).toBeInTheDocument();
		expect(screen.getByText('12 Passen gewertet')).toBeInTheDocument();
		expect(screen.queryByText(/Zu wenig Daten/)).not.toBeInTheDocument();
	});

	it.each([
		['consistent', 'Konstant', 'bg-primary'],
		['fluctuating', 'Schwankend', 'bg-warning'],
		['very_consistent', 'Sehr konstant', 'bg-success']
	])('renders rating %s', async (rating, label, cls) => {
		mockGet.mockResolvedValue(cons({ rating }));
		render(ShooterConsistency, { memberId: 7, eventId: 5 });
		const badge = await screen.findByText(label);
		expect(badge.className).toContain(cls);
	});

	it('shows info alert and no rating with too little data', async () => {
		mockGet.mockResolvedValue(cons({ pass_count: 4, enough_data: false, rating: null }));
		render(ShooterConsistency, { memberId: 7, eventId: null });
		expect(await screen.findByText('Zu wenig Daten (mindestens 10 Passen)')).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(7, null);
		expect(screen.queryByText('Einstufung')).not.toBeInTheDocument();
	});

	it('shows dash when variation coefficient is missing', async () => {
		mockGet.mockResolvedValue(cons({ variation_coefficient: null, rating: null }));
		render(ShooterConsistency, { memberId: 7, eventId: 5 });
		await screen.findByText('Variationskoeffizient');
		expect(screen.getByText('–')).toBeInTheDocument();
	});

	it('shows empty state without data', async () => {
		mockGet.mockResolvedValue(
			cons({ pass_count: 0, enough_data: false, set: null, arrow: null, rating: null })
		);
		render(ShooterConsistency, { memberId: 7, eventId: 5 });
		expect(await screen.findByText('Noch keine Pfeilwerte.')).toBeInTheDocument();
	});

	it('reloads when the season changes', async () => {
		mockGet.mockResolvedValue(cons());
		const { rerender } = render(ShooterConsistency, { memberId: 7, eventId: 5 });
		await screen.findByText('15.00');
		await rerender({ memberId: 7, eventId: 6 });
		await waitFor(() => expect(mockGet).toHaveBeenCalledWith(7, 6));
		expect(mockGet).toHaveBeenCalledTimes(2);
	});

	it('reports errors via toast', async () => {
		const err = new Error('boom');
		mockGet.mockRejectedValue(err);
		render(ShooterConsistency, { memberId: 7, eventId: 5 });
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		expect(screen.getByText('Noch keine Pfeilwerte.')).toBeInTheDocument();
	});
});
