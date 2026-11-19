import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import KiEntwurfModal from '../../lib/components/KiEntwurfModal.svelte';
import { APIError } from '../../lib/api/client';

const mockAuth = vi.hoisted(() => ({ initialized: true, accessToken: 'token' }));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/ki', () => ({
	kiApi: { createLigaBerichtEntwurf: vi.fn(), getStatus: vi.fn() }
}));
vi.mock('$lib/api/public', () => ({
	publicApi: { listVeranstaltungen: vi.fn(), listWettkampftage: vi.fn() }
}));

import { kiApi } from '$lib/api/ki';
import { publicApi } from '$lib/api/public';
import { toasts, toastFromError } from '$lib/stores/toast.svelte';

const erstelle = kiApi.createLigaBerichtEntwurf as ReturnType<typeof vi.fn>;
const listVa = publicApi.listVeranstaltungen as ReturnType<typeof vi.fn>;
const listTage = publicApi.listWettkampftage as ReturnType<typeof vi.fn>;

const STATUS = {
	enabled: true,
	period: 'monat' as const,
	period_end: '2026-12-01T00:00:00+01:00',
	budget_unit: 'eur' as const,
	budget_total: 2,
	budget_used: 0.6,
	budget_remaining: 1.4,
	styles: [
		{ key: 'sachlich', label: 'Sachlich' },
		{ key: 'lebendig', label: 'Lebendig' }
	],
	lengths: [
		{ key: 'kurz', label: 'Kurz (ca. 100 Wörter)' },
		{ key: 'mittel', label: 'Mittel (ca. 250 Wörter)' }
	]
};

const ERGEBNIS = {
	text_html: '<h2>Titel</h2><p>Text</p>',
	teaser: 'Kurzer Anreiz',
	budget_unit: 'eur' as const,
	budget_remaining: 1.39,
	input_tokens: 1000,
	output_tokens: 500
};

function props(over: Record<string, unknown> = {}) {
	return {
		open: true,
		ligaId: 1,
		status: STATUS,
		onClose: vi.fn(),
		onResult: vi.fn(),
		...over
	};
}

async function bereit(over: Record<string, unknown> = {}) {
	const p = props(over);
	const view = render(KiEntwurfModal, p);
	await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
	return { ...view, p, user: userEvent.setup() };
}

describe('KiEntwurfModal (Issue #155)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		listVa.mockResolvedValue([
			{ id: 7, sport_year: 2026, phase: 2 },
			{ id: 5, sport_year: 2025, phase: 3 }
		]);
		listTage.mockResolvedValue([
			{ id: 11, day_number: 1, date: '2020-11-08' },
			{ id: 12, day_number: 2, date: '2099-12-06' }
		]);
		erstelle.mockResolvedValue(ERGEBNIS);
	});

	it('rendert nichts, solange das Modal geschlossen ist, und lädt dann nichts', () => {
		render(KiEntwurfModal, props({ open: false }));
		expect(screen.queryByText('KI-Entwurf erstellen')).not.toBeInTheDocument();
		expect(listVa).not.toHaveBeenCalled();
	});

	it('zeigt Auswahl aus den öffentlichen Daten mit sinnvollen Vorbelegungen', async () => {
		await bereit();
		expect(listVa).toHaveBeenCalledWith(1);
		expect(listTage).toHaveBeenCalledWith(7);
		expect(screen.getByLabelText('Saison')).toHaveValue('7');
		// jüngster bereits stattgefundener Wettkampftag
		expect(screen.getByLabelText('Bezug')).toHaveValue('11');
		expect(screen.getByRole('option', { name: 'Ganze Saison' })).toBeInTheDocument();
		expect(
			screen.getByRole('option', { name: '1. Wettkampftag – 08.11.2020' })
		).toBeInTheDocument();
		expect(screen.getByLabelText('Stil')).toHaveValue('lebendig');
		expect(screen.getByLabelText('Umfang')).toHaveValue('mittel');
		expect(screen.getByLabelText(/Archivdaten/)).not.toBeChecked();
		expect(screen.getByLabelText(/letzten Berichten/)).not.toBeChecked();
	});

	it('zeigt das Rest-Budget in Euro mit Periodenende', async () => {
		await bereit();
		expect(document.getElementById('ki-budget')?.textContent).toMatch(
			/Rest-Budget: 1,40\s*€ von 2,00\s*€ bis 30\.11\.2026/
		);
	});

	it('zeigt das Budget im Token-Modus', async () => {
		await bereit({
			status: { ...STATUS, budget_unit: 'tokens', budget_total: 300000, budget_remaining: 12345 }
		});
		expect(document.getElementById('ki-budget')?.textContent).toMatch(
			/12\.345 Tokens von 300\.000 Tokens/
		);
	});

	it('sperrt das Erstellen bei aufgebrauchtem Budget', async () => {
		await bereit({ status: { ...STATUS, budget_remaining: 0 } });
		expect(screen.getByText('Dein Budget für diese Periode ist aufgebraucht.')).toBeInTheDocument();
		expect(screen.getByRole('button', { name: /Entwurf erstellen/ })).toBeDisabled();
	});

	it('zeigt einen Hinweis und sperrt das Erstellen ohne öffentliche Daten', async () => {
		listVa.mockResolvedValue([]);
		await bereit();
		expect(document.getElementById('ki-keine-daten')).toBeInTheDocument();
		expect(screen.getByRole('button', { name: /Entwurf erstellen/ })).toBeDisabled();
	});

	it('sendet bei gewähltem Wettkampftag genau wettkampftag_id mit allen Optionen', async () => {
		const { p, user } = await bereit();
		await user.selectOptions(screen.getByLabelText('Stil'), 'sachlich');
		await user.selectOptions(screen.getByLabelText('Umfang'), 'kurz');
		await user.type(screen.getByLabelText(/Eigene Hinweise/), '  Kuchenbuffet  ');
		await user.click(screen.getByLabelText(/Archivdaten/));
		await user.click(screen.getByLabelText(/letzten Berichten/));
		await user.click(screen.getByRole('button', { name: /Entwurf erstellen/ }));
		await waitFor(() => expect(erstelle).toHaveBeenCalled());
		expect(erstelle).toHaveBeenCalledWith('token', {
			league_id: 1,
			match_day_id: 11,
			style: 'sachlich',
			length: 'kurz',
			notes: 'Kuchenbuffet',
			archive: true,
			style_examples: true
		});
		await waitFor(() => expect(p.onResult).toHaveBeenCalledWith(ERGEBNIS));
	});

	it('sendet bei „Ganze Saison“ genau veranstaltung_id und lässt leere Hinweise weg', async () => {
		const { user } = await bereit();
		await user.selectOptions(screen.getByLabelText('Bezug'), '');
		await user.click(screen.getByRole('button', { name: /Entwurf erstellen/ }));
		await waitFor(() => expect(erstelle).toHaveBeenCalled());
		const payload = erstelle.mock.calls[0][1];
		expect(payload.event_id).toBe(7);
		expect(payload).not.toHaveProperty('wettkampftag_id');
		expect(payload.notes).toBeUndefined();
	});

	it('lädt die Wettkampftage neu, wenn die Saison gewechselt wird', async () => {
		listTage.mockImplementation(async (id: number) =>
			id === 5
				? [{ id: 21, day_number: 1, date: '2019-10-01' }]
				: [{ id: 11, day_number: 1, date: '2020-11-08' }]
		);
		const { user } = await bereit();
		await user.selectOptions(screen.getByLabelText('Saison'), '5');
		await waitFor(() => expect(listTage).toHaveBeenCalledWith(5));
		await waitFor(() => expect(screen.getByLabelText('Bezug')).toHaveValue('21'));
	});

	it('begrenzt die Hinweise auf 1000 Zeichen und zählt mit', async () => {
		const { user } = await bereit();
		const feld = screen.getByLabelText(/Eigene Hinweise/);
		expect(feld).toHaveAttribute('maxlength', '1000');
		expect(document.getElementById('ki-hinweise-zaehler')?.textContent).toContain('0 / 1000');
		await user.type(feld, 'abc');
		expect(document.getElementById('ki-hinweise-zaehler')?.textContent).toContain('3 / 1000');
	});

	it('sperrt den Button während des Calls (kein Doppel-Submit) und zeigt einen Spinner', async () => {
		let resolve!: (v: unknown) => void;
		erstelle.mockReturnValue(new Promise((r) => (resolve = r)));
		const { user } = await bereit();
		await user.click(screen.getByRole('button', { name: /Entwurf erstellen/ }));
		const busy = await screen.findByRole('button', { name: /Entwurf wird erstellt/ });
		expect(busy).toBeDisabled();
		await user.click(busy);
		expect(erstelle).toHaveBeenCalledTimes(1);
		resolve(ERGEBNIS);
		await waitFor(() =>
			expect(screen.getByRole('button', { name: /Entwurf erstellen/ })).toBeEnabled()
		);
	});

	it.each([
		[
			'Budget aufgebraucht → Freigabedatum',
			{
				detail: 'x',
				reason: 'budget',
				period_end: '2026-12-01T00:00:00+01:00',
				retry_after: null
			},
			429,
			'Dein KI-Budget ist aufgebraucht. Es wird am 01.12.2026 wieder freigegeben.'
		],
		[
			'Cooldown → Meldung des Backends',
			{ detail: 'Bitte warte noch 12 Sekunden bis zum nächsten KI-Entwurf.', reason: 'cooldown' },
			429,
			'Bitte warte noch 12 Sekunden bis zum nächsten KI-Entwurf.'
		],
		['Anbieter-Fehler 502', { detail: 'intern' }, 502, /aktuell nicht erreichbar/],
		['Timeout 504', { detail: 'intern' }, 504, /aktuell nicht erreichbar/],
		['nicht eingerichtet 503', { detail: 'x' }, 503, 'Der KI-Entwurf ist nicht eingerichtet.']
	])(
		'%s: Toast, Modal bleibt offen und Eingaben bleiben erhalten',
		async (_n, data, status, erwartet) => {
			erstelle.mockRejectedValue(new APIError(status, data));
			const { p, user } = await bereit();
			await user.type(screen.getByLabelText(/Eigene Hinweise/), 'Mein Hinweis');
			await user.click(screen.getByRole('button', { name: /Entwurf erstellen/ }));
			await waitFor(() => expect(toasts.error).toHaveBeenCalled());
			const text = (toasts.error as ReturnType<typeof vi.fn>).mock.calls[0][0] as string;
			if (typeof erwartet === 'string') expect(text).toBe(erwartet);
			else expect(text).toMatch(erwartet);
			expect(p.onResult).not.toHaveBeenCalled();
			expect(screen.getByText('KI-Entwurf erstellen')).toBeInTheDocument();
			expect(screen.getByLabelText(/Eigene Hinweise/)).toHaveValue('Mein Hinweis');
			expect(screen.getByRole('button', { name: /Entwurf erstellen/ })).toBeEnabled();
		}
	);

	it('übergibt andere Fehler (z. B. 422) an die allgemeine Fehleranzeige', async () => {
		erstelle.mockRejectedValue(new APIError(422, { detail: 'ungültig' }));
		const { user } = await bereit();
		await user.click(screen.getByRole('button', { name: /Entwurf erstellen/ }));
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
	});

	it('setzt beim erneuten Öffnen den kompletten Zustand zurück', async () => {
		const { rerender, user } = await bereit();
		await user.type(screen.getByLabelText(/Eigene Hinweise/), 'alt');
		await user.click(screen.getByLabelText(/Archivdaten/));
		await user.selectOptions(screen.getByLabelText('Stil'), 'sachlich');
		await rerender({ open: false });
		await waitFor(() => expect(screen.queryByText('KI-Entwurf erstellen')).not.toBeInTheDocument());
		await rerender({ open: true });
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByLabelText(/Eigene Hinweise/)).toHaveValue('');
		expect(screen.getByLabelText(/Archivdaten/)).not.toBeChecked();
		expect(screen.getByLabelText('Stil')).toHaveValue('lebendig');
	});

	it('Abbrechen schließt über onClose', async () => {
		const { p, user } = await bereit();
		await user.click(screen.getByRole('button', { name: /Abbrechen/ }));
		expect(p.onClose).toHaveBeenCalled();
	});

	it('meldet einen Ladefehler der Auswahl und sperrt das Erstellen', async () => {
		listVa.mockRejectedValue(new Error('boom'));
		await bereit();
		expect(toasts.error).toHaveBeenCalledWith('Die Auswahl konnte nicht geladen werden.');
		expect(screen.getByRole('button', { name: /Entwurf erstellen/ })).toBeDisabled();
	});
});
