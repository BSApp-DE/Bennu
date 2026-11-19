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
		getShooterConsistency: vi.fn(),
		getShooterFormCurve: vi.fn(),
		getShooterPersonalBests: vi.fn(),
		getShooterSetProgression: vi.fn()
	}
}));

import { publicApi } from '$lib/api/public';

const fn = (name: keyof typeof publicApi) => publicApi[name] as ReturnType<typeof vi.fn>;

describe('Schützenseite — Statistik-Tabs', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		fn('getSchuetze').mockResolvedValue({
			id: 7,
			first_name: 'Max',
			last_name: 'Muster',
			bio: '',
			photo_url: null,
			club: { id: 1, name: 'BSC' },
			statistics: [{ event_id: 11, league_name: 'Liga A', season: '2025/2026', average: 8.1 }]
		});
		fn('getShooterHitDistribution').mockResolvedValue({
			event_id: 11,
			arrow_count: 0,
			distribution: []
		});
		fn('getShooterConsistency').mockResolvedValue({
			event_id: 11,
			pass_count: 0,
			enough_data: false,
			set: null,
			arrow: null,
			variation_coefficient: null,
			rating: null
		});
		fn('getShooterSetProgression').mockResolvedValue({
			event_id: 11,
			overall_average: null,
			sets: [1, 2, 3, 4, 5].map((n) => ({ set_number: n, pass_count: 0, average: null }))
		});
		fn('getShooterPersonalBests').mockResolvedValue({
			event_id: 11,
			best_set: null,
			best_match: null
		});
		fn('getShooterFormCurve').mockResolvedValue({
			event_id: 11,
			season: '2025/2026',
			season_average: null,
			days: []
		});
	});

	it('shows only the active tab and loads the others lazily', async () => {
		render(Page);
		const hitTab = await screen.findByRole('button', { name: 'Trefferverteilung' });
		expect(hitTab).toHaveClass('active');
		await waitFor(() => expect(fn('getShooterHitDistribution')).toHaveBeenCalledWith(7, 11));
		expect(fn('getShooterConsistency')).not.toHaveBeenCalled();
		expect(fn('getShooterFormCurve')).not.toHaveBeenCalled();

		await userEvent.click(screen.getByRole('button', { name: 'Konstanz' }));
		await waitFor(() => expect(fn('getShooterConsistency')).toHaveBeenCalledWith(7, 11));
		expect(screen.getByRole('button', { name: 'Konstanz' })).toHaveClass('active');
		expect(hitTab).not.toHaveClass('active');

		await userEvent.click(screen.getByRole('button', { name: 'Formkurve' }));
		await waitFor(() => expect(fn('getShooterFormCurve')).toHaveBeenCalledWith(7, 11));

		await userEvent.click(screen.getByRole('button', { name: 'Leistung nach Satz' }));
		await waitFor(() => expect(fn('getShooterSetProgression')).toHaveBeenCalledWith(7, 11));

		await userEvent.click(screen.getByRole('button', { name: 'Bestleistungen' }));
		await waitFor(() => expect(fn('getShooterPersonalBests')).toHaveBeenCalledWith(7, 11));
	});

	it('keeps the selected tab when the season changes', async () => {
		render(Page);
		await userEvent.click(await screen.findByRole('button', { name: 'Konstanz' }));
		await waitFor(() => expect(fn('getShooterConsistency')).toHaveBeenCalledWith(7, 11));
		await userEvent.selectOptions(screen.getByLabelText('Saison'), 'all');
		await waitFor(() => expect(fn('getShooterConsistency')).toHaveBeenCalledWith(7, null));
		expect(screen.getByRole('button', { name: 'Konstanz' })).toHaveClass('active');
	});

	it('shows the all-seasons hint on the form curve tab without calling the API', async () => {
		render(Page);
		await userEvent.click(await screen.findByRole('button', { name: 'Formkurve' }));
		await waitFor(() => expect(fn('getShooterFormCurve')).toHaveBeenCalledWith(7, 11));
		await userEvent.selectOptions(screen.getByLabelText('Saison'), 'all');
		expect(await screen.findByText(/Bitte wähle oben eine Saison aus/)).toBeInTheDocument();
		expect(fn('getShooterFormCurve')).toHaveBeenCalledTimes(1);
	});
});
