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

const mockVeranstaltungen = [{ id: 10, sportjahr: 2025, phase: 2 }];
const mockWettkampftage = [{ id: 100, tag: 1, datum: '2025-09-01' }];

const ergebnis = () => ({
	nr: 1,
	begegnung: 1,
	match_id: 1,
	mannschaft_name: 'Verein A 1',
	gegner_name: 'Verein B 1',
	satz1: 21,
	satz2: 22,
	satz3: null,
	satz4: null,
	satz5: null,
	gegner_satz1: 20,
	gegner_satz2: 19,
	gegner_satz3: null,
	gegner_satz4: null,
	gegner_satz5: null,
	satzpunkte_heim: 2,
	satzpunkte_gast: 0,
	matchpunkte_heim: 2,
	matchpunkte_gast: 0
});

describe('PublicErgebnisse', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(publicApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue(
			mockVeranstaltungen
		);
		(publicApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue(
			mockWettkampftage
		);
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
