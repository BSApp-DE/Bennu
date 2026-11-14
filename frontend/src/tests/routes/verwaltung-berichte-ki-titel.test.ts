import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import BerichtFormPage from '../../routes/verwaltung/berichte/[id]/+page.svelte';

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
import { kiApi } from '$lib/api/ki';
import { publicApi } from '$lib/api/public';

const erstelle = kiApi.createLigaBerichtEntwurf as ReturnType<typeof vi.fn>;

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
	titel: 'KI-Überschrift',
	text_html: '<p>KI-Text ohne Überschrift</p>',
	teaser: 'KI-Teaser',
	budget_einheit: 'eur',
	budget_rest: 1.39,
	input_tokens: 1000,
	output_tokens: 500
};

describe('Liga-Bericht-Formular — KI-Entwurf füllt auch den Titel', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		pageStore.id = 'neu';
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 1, name: 'Württembergliga' }
		]);
		(kiApi.getStatus as ReturnType<typeof vi.fn>).mockResolvedValue(STATUS);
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

	const titelFeld = () => screen.getByLabelText('Titel') as HTMLInputElement;
	const textFeld = () => screen.getByLabelText('Text') as HTMLTextAreaElement;
	const teaserFeld = () => screen.getByLabelText('Teaser (optional)') as HTMLTextAreaElement;

	it('legt die Überschrift in das Titelfeld und nicht in den Text', async () => {
		const user = await ready();
		await erzeuge(user);
		await waitFor(() => expect(titelFeld()).toHaveValue('KI-Überschrift'));
		expect(textFeld()).toHaveValue('<p>KI-Text ohne Überschrift</p>');
		expect(textFeld().value).not.toContain('KI-Überschrift');
		expect(teaserFeld()).toHaveValue('KI-Teaser');
	});

	it('fragt nach, wenn bereits ein Titel steht; „Anfügen“ behält ihn', async () => {
		const user = await ready();
		await user.type(titelFeld(), 'Mein Titel');
		await erzeuge(user);
		await screen.findByText('KI-Entwurf übernehmen');
		await user.click(screen.getByRole('button', { name: /Anfügen/ }));
		await waitFor(() => expect(textFeld()).toHaveValue('<p>KI-Text ohne Überschrift</p>'));
		expect(titelFeld()).toHaveValue('Mein Titel');
	});

	it('„Überschreiben“ ersetzt den Titel', async () => {
		const user = await ready();
		await user.type(titelFeld(), 'Mein Titel');
		await erzeuge(user);
		await screen.findByText('KI-Entwurf übernehmen');
		await user.click(screen.getByRole('button', { name: /Überschreiben/ }));
		await waitFor(() => expect(titelFeld()).toHaveValue('KI-Überschrift'));
	});

	it('ein leerer KI-Titel überschreibt nie einen vorhandenen', async () => {
		erstelle.mockResolvedValue({ ...ERGEBNIS, titel: '' });
		const user = await ready();
		await user.type(titelFeld(), 'Mein Titel');
		await user.type(textFeld(), '<p>alt</p>');
		await erzeuge(user);
		await screen.findByText('KI-Entwurf übernehmen');
		await user.click(screen.getByRole('button', { name: /Überschreiben/ }));
		await waitFor(() => expect(textFeld()).toHaveValue('<p>KI-Text ohne Überschrift</p>'));
		expect(titelFeld()).toHaveValue('Mein Titel');
	});

	it('funktioniert weiter, wenn die Antwort keinen Titel enthält (älteres Backend)', async () => {
		const { titel: _t, ...ohneTitel } = ERGEBNIS;
		void _t;
		erstelle.mockResolvedValue(ohneTitel);
		const user = await ready();
		await erzeuge(user);
		await waitFor(() => expect(textFeld()).toHaveValue('<p>KI-Text ohne Überschrift</p>'));
		expect(titelFeld()).toHaveValue('');
	});
});
