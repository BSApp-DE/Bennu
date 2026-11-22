import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import PublicErgebnisse from '$lib/components/PublicErgebnisse.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		listVeranstaltungen: vi.fn(),
		listWettkampftage: vi.fn(),
		getErgebnisse: vi.fn()
	}
}));
vi.mock('$lib/pdf/publicPrint', () => ({ downloadErgebnislistePdf: vi.fn() }));

import { publicApi } from '$lib/api/public';
import { downloadErgebnislistePdf } from '$lib/pdf/publicPrint';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockVeranstaltungen = [{ id: 10, sport_year: 2025, phase: 2 }];
const mockWettkampftage = [{ id: 100, day_number: 1, date: '2025-09-01' }];

const ergebnis = () => ({
	nr: 1,
	pairing: 1,
	match_id: 1,
	team_name: 'Verein A 1',
	opponent_name: 'Verein B 1',
	set1: 21,
	set2: 22,
	set3: null,
	set4: null,
	set5: null,
	opponent_set1: 20,
	opponent_set2: 19,
	opponent_set3: null,
	opponent_set4: null,
	opponent_set5: null,
	set_points_home: 2,
	set_points_away: 0,
	match_points_home: 2,
	match_points_away: 0
});

describe('PublicErgebnisse', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(publicApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue(
			mockVeranstaltungen
		);
		(publicApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue(mockWettkampftage);
		(publicApi.getErgebnisse as ReturnType<typeof vi.fn>).mockResolvedValue([ergebnis()]);
	});

	it('lädt und zeigt den Download-Button ohne Modal, kein Vorlagen-Auswahl-Dialog', async () => {
		render(PublicErgebnisse, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Verein A 1')).toBeInTheDocument());

		const button = screen.getByRole('button', { name: /pdf/i });
		expect(button).toBeInTheDocument();
	});

	it('lädt die PDF-Erstellung direkt beim Klick herunter (kein Modal)', async () => {
		(downloadErgebnislistePdf as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
		render(PublicErgebnisse, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Verein A 1')).toBeInTheDocument());

		const user = userEvent.setup();
		await user.click(screen.getByRole('button', { name: /pdf/i }));

		await waitFor(() => expect(downloadErgebnislistePdf).toHaveBeenCalledWith(100, 1));
	});

	it('zeigt einen Toast bei Fehler während des PDF-Downloads', async () => {
		const error = new Error('boom');
		(downloadErgebnislistePdf as ReturnType<typeof vi.fn>).mockRejectedValue(error);
		render(PublicErgebnisse, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Verein A 1')).toBeInTheDocument());

		const user = userEvent.setup();
		await user.click(screen.getByRole('button', { name: /pdf/i }));

		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(error));
	});
});
