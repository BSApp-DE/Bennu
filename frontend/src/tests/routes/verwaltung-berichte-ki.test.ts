import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import BerichtFormPage from '../../routes/verwaltung/berichte/[id]/+page.svelte';
import { APIError } from '../../lib/api/client';

const pageStore = vi.hoisted(() => ({ id: 'neu' }));
const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { id: 1, is_staff: true, username: 'admin', email: 'a@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn((_p: string) => false),
	hasGroup: vi.fn(() => false)
}));

vi.mock('$app/stores', async () => {
	const { readable } = await import('svelte/store');
	return { page: readable({ params: pageStore, url: new URL('http://localhost/') }) };
});
vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/components/RichTextEditor.svelte', async () => ({
	default: (await import('./RichTextEditorStub.svelte')).default
}));
vi.mock('$lib/api/wettkampf', () => ({ wettkampfApi: { listLigen: vi.fn() } }));
vi.mock('$lib/api/homepage', () => ({
	homepageApi: {
		getLigaBerichteVerwaltung: vi.fn(),
		createLigaBericht: vi.fn(),
		updateLigaBericht: vi.fn(),
		uploadLigaBerichtBild: vi.fn(),
		deleteLigaBerichtBild: vi.fn()
	}
}));
vi.mock('$lib/api/ki', () => ({
	kiApi: { getStatus: vi.fn(), createLigaBerichtEntwurf: vi.fn() }
}));
vi.mock('$lib/api/public', () => ({
	publicApi: { listVeranstaltungen: vi.fn(), listWettkampftage: vi.fn() }
}));

import { wettkampfApi } from '$lib/api/wettkampf';
import { homepageApi } from '$lib/api/homepage';
import { kiApi } from '$lib/api/ki';
import { publicApi } from '$lib/api/public';
import { toasts, toastFromError } from '$lib/stores/toast.svelte';

const getStatus = kiApi.getStatus as ReturnType<typeof vi.fn>;
const erstelle = kiApi.createLigaBerichtEntwurf as ReturnType<typeof vi.fn>;
const listLigen = wettkampfApi.listLigen as ReturnType<typeof vi.fn>;

const STATUS = {
	enabled: true,
	periode: 'monat',
	periode_ende: '2026-12-01T00:00:00+01:00',
	budget_einheit: 'eur',
	budget_gesamt: 2,
	budget_verbraucht: 0.6,
	budget_rest: 1.4,
	stile: [{ key: 'lebendig', label: 'Lebendig' }],
	umfaenge: [{ key: 'mittel', label: 'Mittel (ca. 250 Wörter)' }]
};

const ERGEBNIS = {
	text_html: '<h2>KI-Titel</h2><p>KI-Text</p>',
	teaser: 'KI-Teaser',
	budget_einheit: 'eur',
	budget_rest: 1.39,
	input_tokens: 1000,
	output_tokens: 500
};

const bestehend = {
	autor: 'Max Autor',
	id: 5,
	titel: 'Auftakt',
	auszug: 'a',
	teaser: '',
	text: '<p>Vorhandener Text</p>',
	veroeffentlicht_am: '2026-11-08',
	bild_url: null as string | null,
	quelle: '',
	quelle_url: '',
	liga_id: 1,
	liga_name: 'Württembergliga',
	erstellt_am: '2026-11-08T10:00:00Z',
	erstellt_von_name: 'Erika',
	zuletzt_bearbeitet_von_name: 'Erika',
	zuletzt_bearbeitet_am: '2026-11-09T09:30:00Z'
};

describe('Liga-Bericht-Formular — KI-Entwurf (Issue #155)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		pageStore.id = 'neu';
		mockAuth.user = { ...mockAuth.user, is_staff: true };
		mockAuth.hasPermission.mockReturnValue(false);
		listLigen.mockResolvedValue([{ id: 1, name: 'Württembergliga' }]);
		(homepageApi.getLigaBerichteVerwaltung as ReturnType<typeof vi.fn>).mockResolvedValue([
			bestehend
		]);
		getStatus.mockResolvedValue(STATUS);
		erstelle.mockResolvedValue(ERGEBNIS);
		(publicApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 7, sportjahr: 2026, phase: 2 }
		]);
		(publicApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 11, tag: 1, datum: '2020-11-08' }
		]);
	});

	async function ready() {
		render(BerichtFormPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return userEvent.setup();
	}

	async function erzeuge(user: ReturnType<typeof userEvent.setup>) {
		await user.click(await screen.findByRole('button', { name: /KI-Entwurf/ }));
		await waitFor(() =>
			expect(screen.getByRole('button', { name: /Entwurf erstellen/ })).toBeEnabled()
		);
		await user.click(screen.getByRole('button', { name: /Entwurf erstellen/ }));
		await waitFor(() => expect(erstelle).toHaveBeenCalled());
	}

	const textFeld = () => screen.getByLabelText('Text') as HTMLTextAreaElement;
	const teaserFeld = () => screen.getByLabelText('Teaser (optional)') as HTMLTextAreaElement;

	// ── Sichtbarkeit des Buttons ──────────────────────────────────────────────

	it('zeigt den Button bei aktivem Feature und gewählter Liga', async () => {
		await ready();
		expect(await screen.findByRole('button', { name: /KI-Entwurf/ })).toBeInTheDocument();
		expect(getStatus).toHaveBeenCalledWith('token');
	});

	it('blendet den Button ohne gewählte Liga aus und zeigt ihn nach der Auswahl', async () => {
		listLigen.mockResolvedValue([
			{ id: 1, name: 'Württembergliga' },
			{ id: 2, name: 'Badenliga' }
		]);
		const user = await ready();
		await waitFor(() => expect(getStatus).toHaveBeenCalled());
		expect(screen.queryByRole('button', { name: /KI-Entwurf/ })).not.toBeInTheDocument();
		await user.selectOptions(screen.getByLabelText('Liga'), '2');
		expect(await screen.findByRole('button', { name: /KI-Entwurf/ })).toBeInTheDocument();
	});

	it('blendet den Button still aus, wenn das Feature nicht eingerichtet ist', async () => {
		getStatus.mockResolvedValue({ ...STATUS, enabled: false, budget_rest: null });
		await ready();
		await waitFor(() => expect(getStatus).toHaveBeenCalled());
		expect(screen.queryByRole('button', { name: /KI-Entwurf/ })).not.toBeInTheDocument();
		expect(toasts.error).not.toHaveBeenCalled();
		expect(toastFromError).not.toHaveBeenCalled();
	});

	it.each([
		['403', new APIError(403, { detail: 'x' })],
		['503', new APIError(503, { detail: 'x' })],
		['Netzwerkfehler', new APIError(0, { detail: 'offline' })]
	])('blendet den Button bei Statusfehler %s still aus (kein Toast)', async (_n, fehler) => {
		getStatus.mockRejectedValue(fehler);
		await ready();
		await waitFor(() => expect(getStatus).toHaveBeenCalled());
		expect(screen.queryByRole('button', { name: /KI-Entwurf/ })).not.toBeInTheDocument();
		expect(toasts.error).not.toHaveBeenCalled();
		expect(toastFromError).not.toHaveBeenCalled();
	});

	it('lädt den Status nicht ohne Berechtigung', async () => {
		mockAuth.user = { ...mockAuth.user, is_staff: false };
		render(BerichtFormPage);
		await Promise.resolve();
		expect(getStatus).not.toHaveBeenCalled();
	});

	// ── Entwurf übernehmen ────────────────────────────────────────────────────

	it('fügt den Entwurf in einen leeren Editor ein, füllt den Teaser und zeigt den KI-Hinweis', async () => {
		const user = await ready();
		expect(document.getElementById('ki-hinweis')).toBeNull();
		await erzeuge(user);
		await waitFor(() => expect(textFeld()).toHaveValue(ERGEBNIS.text_html));
		expect(teaserFeld()).toHaveValue('KI-Teaser');
		expect(screen.queryByText('KI-Entwurf übernehmen')).not.toBeInTheDocument();
		expect(document.getElementById('ki-hinweis')?.textContent).toContain(
			'Dieser Text wurde mit KI erstellt. Bitte prüfe Inhalt und Fakten vor dem Speichern.'
		);
		// Nichts wird automatisch gespeichert
		expect(homepageApi.createLigaBericht).not.toHaveBeenCalled();
		expect(homepageApi.updateLigaBericht).not.toHaveBeenCalled();
	});

	it('aktualisiert das Rest-Budget aus der Antwort', async () => {
		const user = await ready();
		await erzeuge(user);
		await waitFor(() => expect(textFeld()).toHaveValue(ERGEBNIS.text_html));
		await user.click(screen.getByRole('button', { name: /KI-Entwurf/ }));
		await waitFor(() =>
			expect(document.getElementById('ki-budget')?.textContent).toMatch(/Rest-Budget: 1,39\s*€/)
		);
	});

	describe('Editor enthält bereits Inhalt', () => {
		async function mitText(user: ReturnType<typeof userEvent.setup>, teaser = '') {
			await user.type(textFeld(), '<p>Mein Text</p>');
			if (teaser) await user.type(teaserFeld(), teaser);
			await erzeuge(user);
			await screen.findByText('KI-Entwurf übernehmen');
		}

		it('fragt nach und fügt bei „Anfügen“ an; ein vorhandener Teaser bleibt', async () => {
			const user = await ready();
			await mitText(user, 'Mein Teaser');
			await user.click(screen.getByRole('button', { name: /Anfügen/ }));
			await waitFor(() => expect(textFeld()).toHaveValue('<p>Mein Text</p>' + ERGEBNIS.text_html));
			expect(teaserFeld()).toHaveValue('Mein Teaser');
			expect(document.getElementById('ki-hinweis')).toBeInTheDocument();
		});

		it('„Anfügen“ füllt einen leeren Teaser', async () => {
			const user = await ready();
			await mitText(user);
			await user.click(screen.getByRole('button', { name: /Anfügen/ }));
			await waitFor(() => expect(teaserFeld()).toHaveValue('KI-Teaser'));
		});

		it('„Überschreiben“ ersetzt Text und Teaser', async () => {
			const user = await ready();
			await mitText(user, 'Mein Teaser');
			await user.click(screen.getByRole('button', { name: /Überschreiben/ }));
			await waitFor(() => expect(textFeld()).toHaveValue(ERGEBNIS.text_html));
			expect(teaserFeld()).toHaveValue('KI-Teaser');
		});

		it('ein leerer KI-Teaser überschreibt nie einen vorhandenen', async () => {
			erstelle.mockResolvedValue({ ...ERGEBNIS, teaser: '' });
			const user = await ready();
			await mitText(user, 'Mein Teaser');
			await user.click(screen.getByRole('button', { name: /Überschreiben/ }));
			await waitFor(() => expect(textFeld()).toHaveValue(ERGEBNIS.text_html));
			expect(teaserFeld()).toHaveValue('Mein Teaser');
		});

		it('„Abbrechen“ lässt alles unverändert und zeigt keinen KI-Hinweis', async () => {
			const user = await ready();
			await mitText(user, 'Mein Teaser');
			await user.click(screen.getByRole('button', { name: /Abbrechen/ }));
			await waitFor(() =>
				expect(screen.queryByText('KI-Entwurf übernehmen')).not.toBeInTheDocument()
			);
			expect(textFeld()).toHaveValue('<p>Mein Text</p>');
			expect(teaserFeld()).toHaveValue('Mein Teaser');
			expect(document.getElementById('ki-hinweis')).toBeNull();
		});
	});

	it('fragt auch bei leerem Editor nach, wenn der Teaser überschrieben würde', async () => {
		const user = await ready();
		await user.type(teaserFeld(), 'Mein Teaser');
		await erzeuge(user);
		await screen.findByText('KI-Entwurf übernehmen');
		await user.click(screen.getByRole('button', { name: /Anfügen/ }));
		await waitFor(() => expect(textFeld()).toHaveValue(ERGEBNIS.text_html));
		expect(teaserFeld()).toHaveValue('Mein Teaser');
	});

	it('speichert den übernommenen Entwurf erst nach „Speichern“ — mit Text und Teaser', async () => {
		(homepageApi.createLigaBericht as ReturnType<typeof vi.fn>).mockResolvedValue(bestehend);
		const user = await ready();
		await user.type(screen.getByLabelText('Titel'), 'Titel');
		await user.type(screen.getByLabelText('Autor'), 'Max Autor');
		await erzeuge(user);
		await waitFor(() => expect(textFeld()).toHaveValue(ERGEBNIS.text_html));
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(homepageApi.createLigaBericht).toHaveBeenCalled());
		const payload = (homepageApi.createLigaBericht as ReturnType<typeof vi.fn>).mock.calls[0][1];
		expect(payload.text).toBe(ERGEBNIS.text_html);
		expect(payload.teaser).toBe('KI-Teaser');
	});

	it('übernimmt beim Bearbeiten eines bestehenden Berichts einen Entwurf nach Rückfrage', async () => {
		pageStore.id = '5';
		const user = await ready();
		await erzeuge(user);
		await screen.findByText('KI-Entwurf übernehmen');
		await user.click(screen.getByRole('button', { name: /Überschreiben/ }));
		await waitFor(() => expect(document.getElementById('ki-hinweis')).toBeInTheDocument());
	});
});
