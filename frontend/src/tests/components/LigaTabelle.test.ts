import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LigaTabelle from '$lib/components/LigaTabelle.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/wettkampf', () => ({
	wettkampfApi: {
		getTabelle: vi.fn(),
		listWettkampftage: vi.fn(),
		setVorteil: vi.fn(),
		removeVorteil: vi.fn()
	}
}));

import { wettkampfApi } from '$lib/api/wettkampf';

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

describe('LigaTabelle', () => {
	beforeEach(() => {
		vi.mocked(wettkampfApi.getTabelle).mockReset();
		vi.mocked(wettkampfApi.setVorteil).mockReset();
		vi.mocked(wettkampfApi.removeVorteil).mockReset();
	});

	it('shows a star badge for teams with hat_vorteil', async () => {
		vi.mocked(wettkampfApi.getTabelle).mockResolvedValue([
			eintrag({ team_id: 1, team_name: 'Team A', has_advantage: true }),
			eintrag({ team_id: 2, team_name: 'Team B', has_advantage: false })
		]);
		render(LigaTabelle, { veranstaltungId: 10, token: 'tok' });
		await waitFor(() => expect(screen.getByText('Team A')).toBeInTheDocument());
		expect(document.getElementById('vorteil-badge-1')).toBeInTheDocument();
		expect(document.getElementById('vorteil-badge-2')).not.toBeInTheDocument();
	});

	it('does not show the toggle action when canManageVorteil is false', async () => {
		vi.mocked(wettkampfApi.getTabelle).mockResolvedValue([
			eintrag({ team_id: 1, match_points: 2, set_points_net: 4 }),
			eintrag({ team_id: 2, match_points: 2, set_points_net: 4 })
		]);
		render(LigaTabelle, {
			veranstaltungId: 10,
			token: 'tok',
			wettkampftagId: 5,
			canManageVorteil: false
		});
		await waitFor(() => expect(wettkampfApi.getTabelle).toHaveBeenCalled());
		expect(document.getElementById('vorteil-toggle-1')).not.toBeInTheDocument();
	});

	it('shows the toggle action only for rows tied with a neighbor when authorized', async () => {
		vi.mocked(wettkampfApi.getTabelle).mockResolvedValue([
			eintrag({ team_id: 1, match_points: 2, set_points_net: 4 }),
			eintrag({ team_id: 2, match_points: 2, set_points_net: 4 }),
			eintrag({ team_id: 3, match_points: 0, set_points_net: -8 })
		]);
		render(LigaTabelle, {
			veranstaltungId: 10,
			token: 'tok',
			wettkampftagId: 5,
			canManageVorteil: true
		});
		await waitFor(() => expect(document.getElementById('vorteil-toggle-1')).toBeInTheDocument());
		expect(document.getElementById('vorteil-toggle-2')).toBeInTheDocument();
		expect(document.getElementById('vorteil-toggle-3')).not.toBeInTheDocument();
	});

	it('calls setVorteil when toggling a team without an active advantage', async () => {
		const user = userEvent.setup();
		vi.mocked(wettkampfApi.getTabelle).mockResolvedValue([
			eintrag({ team_id: 1, match_points: 2, set_points_net: 4, has_advantage: false }),
			eintrag({ team_id: 2, match_points: 2, set_points_net: 4, has_advantage: false })
		]);
		vi.mocked(wettkampfApi.setVorteil).mockResolvedValue(undefined);
		render(LigaTabelle, {
			veranstaltungId: 10,
			token: 'tok',
			wettkampftagId: 5,
			canManageVorteil: true
		});
		await waitFor(() => expect(document.getElementById('vorteil-toggle-1')).toBeInTheDocument());
		await user.click(document.getElementById('vorteil-toggle-1')!);
		expect(wettkampfApi.setVorteil).toHaveBeenCalledWith('tok', 5, 1);
	});

	it('calls removeVorteil when toggling a team with an active advantage', async () => {
		const user = userEvent.setup();
		vi.mocked(wettkampfApi.getTabelle).mockResolvedValue([
			eintrag({ team_id: 1, match_points: 2, set_points_net: 4, has_advantage: true }),
			eintrag({ team_id: 2, match_points: 2, set_points_net: 4, has_advantage: false })
		]);
		vi.mocked(wettkampfApi.removeVorteil).mockResolvedValue(undefined);
		render(LigaTabelle, {
			veranstaltungId: 10,
			token: 'tok',
			wettkampftagId: 5,
			canManageVorteil: true
		});
		await waitFor(() => expect(document.getElementById('vorteil-toggle-1')).toBeInTheDocument());
		await user.click(document.getElementById('vorteil-toggle-1')!);
		expect(wettkampfApi.removeVorteil).toHaveBeenCalledWith('tok', 5, 1);
	});
});
