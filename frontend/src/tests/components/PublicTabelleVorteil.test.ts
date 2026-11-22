import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi } from 'vitest';
import PublicTabelle from '$lib/components/PublicTabelle.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		listVeranstaltungen: vi.fn(),
		listWettkampftage: vi.fn(),
		getTabelle: vi.fn()
	}
}));

import { publicApi } from '$lib/api/public';

const mockVeranstaltungen = [{ id: 10, sportjahr: 2025, phase: 2 }];

const eintrag = (overrides: Partial<Record<string, unknown>> = {}) => ({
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
	avg_set_score: 54.25,
	has_advantage: false,
	...overrides
});

describe('PublicTabelle — manueller Vorteil (Issue #71)', () => {
	it('shows a read-only star badge for teams with hat_vorteil', async () => {
		vi.mocked(publicApi.listVeranstaltungen).mockResolvedValue(mockVeranstaltungen as never);
		vi.mocked(publicApi.listWettkampftage).mockResolvedValue([]);
		vi.mocked(publicApi.getTabelle).mockResolvedValue([
			eintrag({ team_id: 1, team_name: 'Team A', has_advantage: true }),
			eintrag({ team_id: 2, team_name: 'Team B', has_advantage: false })
		] as never);

		render(PublicTabelle, { ligaId: 1 });

		await waitFor(() => expect(screen.getByText('Team A')).toBeInTheDocument());
		expect(document.getElementById('vorteil-badge-1')).toBeInTheDocument();
		expect(document.getElementById('vorteil-badge-2')).not.toBeInTheDocument();
	});

	it('does not render any interactive control for the badge', async () => {
		vi.mocked(publicApi.listVeranstaltungen).mockResolvedValue(mockVeranstaltungen as never);
		vi.mocked(publicApi.listWettkampftage).mockResolvedValue([]);
		vi.mocked(publicApi.getTabelle).mockResolvedValue([
			eintrag({ team_id: 1, team_name: 'Team A', has_advantage: true })
		] as never);

		render(PublicTabelle, { ligaId: 1 });

		await waitFor(() => expect(document.getElementById('vorteil-badge-1')).toBeInTheDocument());
		expect(screen.queryByRole('button', { name: /vorteil/i })).not.toBeInTheDocument();
	});
});
