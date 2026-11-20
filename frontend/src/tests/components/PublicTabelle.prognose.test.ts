import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import PublicTabelle from '$lib/components/PublicTabelle.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		listVeranstaltungen: vi.fn(),
		listWettkampftage: vi.fn(),
		getTabelle: vi.fn(),
		getSaisonSimulation: vi.fn()
	}
}));

import { publicApi } from '$lib/api/public';

const row = {
	position: 1,
	team_id: 1,
	team_name: 'Verein A 1',
	club_id: 1,
	club_name: 'Verein A',
	match_points: 2,
	match_points_neg: 0,
	set_points_net: 4,
	set_points_pos: 8,
	set_points_neg: 4,
	start_position: 1,
	avg_set_score: 54.25
};

describe('PublicTabelle — Prognose Saisonende (Issue #197)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		localStorage.clear();
		(publicApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(publicApi.getTabelle as ReturnType<typeof vi.fn>).mockResolvedValue([row]);
	});

	it('zeigt den eingeklappten Abschnitt bei laufender Saison, ohne die Prognose zu laden', async () => {
		(publicApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 10, sport_year: 2025, phase: 2 }
		]);
		render(PublicTabelle, { ligaId: 1 });
		expect(await screen.findByText('Prognose Saisonende (Schätzung)')).toBeInTheDocument();
		expect(publicApi.getSaisonSimulation).not.toHaveBeenCalled();
	});

	it('zeigt den Abschnitt nicht bei abgeschlossener Saison', async () => {
		(publicApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 10, sport_year: 2025, phase: 3 }
		]);
		render(PublicTabelle, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Verein A 1')).toBeInTheDocument());
		expect(screen.queryByText('Prognose Saisonende (Schätzung)')).not.toBeInTheDocument();
	});
});
