import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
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
	...overrides
});

describe('PublicTabelle', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(publicApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue(
			mockVeranstaltungen
		);
		(publicApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		localStorage.clear();
	});

	it('zeigt den Ø-Satz-Wert mit zwei Dezimalstellen und Komma an', async () => {
		(publicApi.getTabelle as ReturnType<typeof vi.fn>).mockResolvedValue([eintrag()]);
		render(PublicTabelle, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('54,25')).toBeInTheDocument());
	});

	it('zeigt "–" wenn eine Mannschaft noch keinen Satz geschossen hat', async () => {
		(publicApi.getTabelle as ReturnType<typeof vi.fn>).mockResolvedValue([
			eintrag({ mannschaft_id: 1, avg_set_score: null })
		]);
		render(PublicTabelle, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('–')).toBeInTheDocument());
	});

	it('sortiert nach Ø Satz beim Klick auf den Spaltenkopf, Position bleibt unverändert', async () => {
		(publicApi.getTabelle as ReturnType<typeof vi.fn>).mockResolvedValue([
			eintrag({ position: 1, mannschaft_id: 1, mannschaft_name: 'Team A', avg_set_score: 50 }),
			eintrag({ position: 2, mannschaft_id: 2, mannschaft_name: 'Team B', avg_set_score: 60 })
		]);
		render(PublicTabelle, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Team A')).toBeInTheDocument());

		const rowsBefore = screen.getAllByRole('row').slice(1);
		expect(rowsBefore[0]).toHaveTextContent('Team A');

		const user = userEvent.setup();
		await user.click(screen.getByText('Ø Satz'));

		const rowsAfter = screen.getAllByRole('row').slice(1);
		expect(rowsAfter[0]).toHaveTextContent('Team B');
		expect(rowsAfter[0]).toHaveTextContent('2');
	});
});
