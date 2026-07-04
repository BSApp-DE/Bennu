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

describe('PublicTabelle — manueller Vorteil (Issue #71)', () => {
	it('shows a read-only star badge for teams with hat_vorteil', async () => {
		vi.mocked(publicApi.listVeranstaltungen).mockResolvedValue(mockVeranstaltungen as never);
		vi.mocked(publicApi.listWettkampftage).mockResolvedValue([]);
		vi.mocked(publicApi.getTabelle).mockResolvedValue([
			eintrag({ mannschaft_id: 1, mannschaft_name: 'Team A', hat_vorteil: true }),
			eintrag({ mannschaft_id: 2, mannschaft_name: 'Team B', hat_vorteil: false })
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
			eintrag({ mannschaft_id: 1, mannschaft_name: 'Team A', hat_vorteil: true })
		] as never);

		render(PublicTabelle, { ligaId: 1 });

		await waitFor(() => expect(document.getElementById('vorteil-badge-1')).toBeInTheDocument());
		expect(screen.queryByRole('button', { name: /vorteil/i })).not.toBeInTheDocument();
	});
});
