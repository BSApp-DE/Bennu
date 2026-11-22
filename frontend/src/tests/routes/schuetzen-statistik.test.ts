import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Page from '../../routes/schuetzen/[id]/+page.svelte';

vi.mock('chart.js/auto', () => ({
	Chart: class {
		destroy() {}
	}
}));
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$app/stores', async () => {
	const { readable } = await import('svelte/store');
	return { page: readable({ params: { id: '7' } }) };
});
vi.mock('$lib/api/public', () => ({
	publicApi: {
		getSchuetze: vi.fn(),
		getShooterHitDistribution: vi.fn(),
		getShooterConsistency: vi.fn()
	}
}));

import { publicApi } from '$lib/api/public';

const emptyDist = (eventId: number | null) => ({
	event_id: eventId,
	arrow_count: 0,
	distribution: []
});

describe('Schützenseite — Statistik-Bereich', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(publicApi.getSchuetze as ReturnType<typeof vi.fn>).mockResolvedValue({
			id: 7,
			first_name: 'Max',
			last_name: 'Muster',
			bio: '',
			photo_url: null,
			club: { id: 1, name: 'BSC' },
			statistics: [
				{ event_id: 11, league_name: 'Liga A', season: '2025/2026', average: 8.1 },
				{ event_id: 10, league_name: 'Liga A', season: '2024/2025', average: 7.9 }
			]
		});
		(publicApi.getShooterHitDistribution as ReturnType<typeof vi.fn>).mockImplementation(
			(_m: number, e: number | null) => Promise.resolve(emptyDist(e ?? null))
		);
		(publicApi.getShooterConsistency as ReturnType<typeof vi.fn>).mockImplementation(
			(_m: number, e: number | null) =>
				Promise.resolve({
					event_id: e ?? null,
					pass_count: 0,
					enough_data: false,
					set: null,
					arrow: null,
					variation_coefficient: null,
					rating: null
				})
		);
	});

	it('defaults to the most recent season and reloads on switch', async () => {
		render(Page);
		const select = (await screen.findByLabelText('Saison')) as HTMLSelectElement;
		expect(select.value).toBe('11');
		await waitFor(() => expect(publicApi.getShooterHitDistribution).toHaveBeenCalledWith(7, 11));
		await userEvent.selectOptions(select, 'all');
		await waitFor(() => expect(publicApi.getShooterHitDistribution).toHaveBeenCalledWith(7, null));
	});
});
