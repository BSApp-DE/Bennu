import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import DurchfuehrungPage from '../../routes/durchfuehrung/+page.svelte';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { is_staff: true, username: 'staff', email: 'a@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn(() => true),
	hasGroup: vi.fn(() => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/api/wettkampf', () => ({
	wettkampfApi: { listAlleWettkampftage: vi.fn() }
}));
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));

import { wettkampfApi } from '$lib/api/wettkampf';

describe('Durchführung Page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.hasPermission.mockReturnValue(true);
		(wettkampfApi.listAlleWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue([]);
	});

	it('shows loading spinner initially', () => {
		render(DurchfuehrungPage);
		expect(screen.getByRole('status')).toBeInTheDocument();
	});

	it('shows empty state when no laufende wettkampftage', async () => {
		render(DurchfuehrungPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		// datatable.empty = "Keine Einträge vorhanden."
		expect(screen.getByText('Keine Einträge vorhanden.')).toBeInTheDocument();
	});

	it('shows Wettkampftag entries grouped by Veranstaltung', async () => {
		(wettkampfApi.listAlleWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue([
			{
				id: 1,
				tag: 1,
				datum: '2026-03-15',
				liga_name: 'Bundesliga',
				liga_id: 1,
				ortsname: 'Sporthalle',
				beginn: '10:00',
				ausrichter_name: 'BSC',
				veranstaltung_id: 1,
				veranstaltung_name: 'Saison 2026',
				veranstaltung_phase: 2,
				total_matches: 4,
				scored_matches: 2
			}
		]);
		render(DurchfuehrungPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText('Saison 2026')).toBeInTheDocument();
	});
});
