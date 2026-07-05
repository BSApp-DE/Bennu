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
	mannschaft_id: 1,
	mannschaft_name: 'Verein A 1',
	verein_id: 1,
	verein_name: 'Verein A',
	matchpunkte: 2,
	matchpunkte_neg: 0,
	satzpunkte_netto: 4,
	satzpunkte_pos: 8,
	satzpunkte_neg: 4,
	startposition: 1,
	avg_set_score: 54.25,
	hat_vorteil: false,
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
			eintrag({ mannschaft_id: 1, mannschaft_name: 'Team A', hat_vorteil: true }),
			eintrag({ mannschaft_id: 2, mannschaft_name: 'Team B', hat_vorteil: false })
		]);
		render(LigaTabelle, { veranstaltungId: 10, token: 'tok' });
		await waitFor(() => expect(screen.getByText('Team A')).toBeInTheDocument());
		expect(document.getElementById('vorteil-badge-1')).toBeInTheDocument();
		expect(document.getElementById('vorteil-badge-2')).not.toBeInTheDocument();
	});

	it('does not show the toggle action when canManageVorteil is false', async () => {
		vi.mocked(wettkampfApi.getTabelle).mockResolvedValue([
			eintrag({ mannschaft_id: 1, matchpunkte: 2, satzpunkte_netto: 4 }),
			eintrag({ mannschaft_id: 2, matchpunkte: 2, satzpunkte_netto: 4 })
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
			eintrag({ mannschaft_id: 1, matchpunkte: 2, satzpunkte_netto: 4 }),
			eintrag({ mannschaft_id: 2, matchpunkte: 2, satzpunkte_netto: 4 }),
			eintrag({ mannschaft_id: 3, matchpunkte: 0, satzpunkte_netto: -8 })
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
			eintrag({ mannschaft_id: 1, matchpunkte: 2, satzpunkte_netto: 4, hat_vorteil: false }),
			eintrag({ mannschaft_id: 2, matchpunkte: 2, satzpunkte_netto: 4, hat_vorteil: false })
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
			eintrag({ mannschaft_id: 1, matchpunkte: 2, satzpunkte_netto: 4, hat_vorteil: true }),
			eintrag({ mannschaft_id: 2, matchpunkte: 2, satzpunkte_netto: 4, hat_vorteil: false })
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
