import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import BerichtFormPage from '../../routes/verwaltung/berichte/[id]/+page.svelte';
import BerichteListePage from '../../routes/verwaltung/berichte/+page.svelte';

const pageStore = vi.hoisted(() => ({ id: 'neu' }));
const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { id: 1, is_staff: true, username: 'erika', email: 'a@b.de', groups: [], permissions: [] },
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
vi.mock('$lib/api/ki', () => ({
	kiApi: {
		getStatus: vi.fn().mockResolvedValue({ enabled: false }),
		createLigaBerichtEntwurf: vi.fn()
	}
}));
vi.mock('$lib/api/homepage', () => ({
	homepageApi: {
		getLigaBerichteVerwaltung: vi.fn(),
		createLigaBericht: vi.fn(),
		updateLigaBericht: vi.fn(),
		uploadLigaBerichtBild: vi.fn(),
		deleteLigaBerichtBild: vi.fn(),
		deleteLigaBericht: vi.fn()
	}
}));

import { homepageApi } from '$lib/api/homepage';
import { wettkampfApi } from '$lib/api/wettkampf';

const create = homepageApi.createLigaBericht as ReturnType<typeof vi.fn>;
const update = homepageApi.updateLigaBericht as ReturnType<typeof vi.fn>;
const verwaltung = homepageApi.getLigaBerichteVerwaltung as ReturnType<typeof vi.fn>;

const bericht = {
	id: 5,
	titel: 'Auftakt',
	auszug: 'a',
	teaser: '',
	text: '<p>Hallo</p>',
	veroeffentlicht_am: '2026-11-08',
	bild_url: null as string | null,
	quelle: '',
	quelle_url: '',
	autor: 'Max Autor',
	liga_id: 1,
	liga_name: 'Württembergliga',
	erstellt_am: '2026-11-08T10:00:00Z',
	erstellt_von_name: 'Erika',
	zuletzt_bearbeitet_von_name: 'Erika',
	zuletzt_bearbeitet_am: '2026-11-09T09:30:00Z'
};

describe('Liga-Bericht-Formular — Autor (Issue #157)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		pageStore.id = 'neu';
		mockAuth.user = { ...mockAuth.user, is_staff: true, username: 'erika' };
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 1, name: 'Württembergliga' }
		]);
		verwaltung.mockResolvedValue([bericht]);
		create.mockResolvedValue(bericht);
		update.mockResolvedValue(bericht);
	});

	async function ready() {
		render(BerichtFormPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return userEvent.setup();
	}

	const autorFeld = () => screen.getByLabelText('Autor') as HTMLInputElement;

	it('zeigt das Pflichtfeld mit Hinweis zur redaktionellen Verantwortung', async () => {
		await ready();
		expect(autorFeld()).toBeRequired();
		expect(autorFeld()).toHaveAttribute('maxlength', '100');
		expect(document.getElementById('autor-hinweis')?.textContent).toContain(
			'redaktionelle Verantwortung'
		);
		expect(document.getElementById('autor-hinweis')?.textContent).toContain('öffentlich');
	});

	it('belegt bei einem neuen Bericht den Autor NICHT mit dem Login-Namen vor', async () => {
		await ready();
		expect(autorFeld()).toHaveValue('');
		expect(autorFeld().value).not.toBe('erika');
	});

	it('sendet den getrimmten, geänderten Autor beim Anlegen', async () => {
		const user = await ready();
		await user.type(screen.getByLabelText('Titel'), 'T');
		await user.type(screen.getByLabelText('Text'), 'x');
		await user.clear(autorFeld());
		await user.type(autorFeld(), '  Pressewart SV Beispiel  ');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(create).toHaveBeenCalled());
		expect(create.mock.calls[0][1].autor).toBe('Pressewart SV Beispiel');
	});

	it('sperrt Speichern ohne Autor (auch nur Leerzeichen)', async () => {
		const user = await ready();
		await user.type(screen.getByLabelText('Titel'), 'T');
		await user.type(screen.getByLabelText('Text'), 'x');
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeDisabled();
		await user.type(autorFeld(), 'Max');
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeEnabled();
		await user.clear(autorFeld());
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeDisabled();
		await user.type(autorFeld(), '   ');
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeDisabled();
		expect(create).not.toHaveBeenCalled();
	});

	it('lädt beim Bearbeiten den gespeicherten Autor (kein Überschreiben mit dem Benutzernamen)', async () => {
		pageStore.id = '5';
		await ready();
		expect(autorFeld()).toHaveValue('Max Autor');
	});

	it('lässt bei einem Altbericht ohne Autor das Feld leer und verlangt einen Autor', async () => {
		pageStore.id = '5';
		verwaltung.mockResolvedValue([{ ...bericht, autor: '' }]);
		const user = await ready();
		expect(autorFeld()).toHaveValue('');
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeDisabled();
		await user.type(autorFeld(), 'Pressewart');
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeEnabled();
	});

	it('sendet beim Ändern den Autor mit und übernimmt die Serverantwort', async () => {
		pageStore.id = '5';
		update.mockResolvedValue({ ...bericht, autor: 'Server Autor' });
		const user = await ready();
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() =>
			expect(update).toHaveBeenCalledWith(
				'token',
				5,
				expect.objectContaining({ autor: 'Max Autor' })
			)
		);
		await waitFor(() => expect(autorFeld()).toHaveValue('Server Autor'));
	});

	it('setzt den Autor beim Wechsel von einem Bericht auf „neu“ zurück', async () => {
		pageStore.id = '5';
		const { unmount } = render(BerichtFormPage);
		await waitFor(() => expect(autorFeld()).toHaveValue('Max Autor'));
		unmount();
		pageStore.id = 'neu';
		await ready();
		expect(autorFeld()).toHaveValue('');
	});

	it('lässt den bestehenden Urheberrechts-Hinweis unverändert', async () => {
		await ready();
		expect(
			screen.getByText(
				/Mit dem Speichern bestätigst Du, dass der Bericht keine Urheberrechte Dritter verletzt und Du die redaktionelle Verantwortung für den Inhalt übernimmst\./
			)
		).toBeInTheDocument();
	});
});

describe('Liga-Berichte-Übersicht — Spalte Autor', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		sessionStorage.clear();
		mockAuth.user = { ...mockAuth.user, is_staff: true };
	});

	it('zeigt den Autor, bei Altberichten einen Gedankenstrich', async () => {
		verwaltung.mockResolvedValue([
			{ ...bericht, id: 1, titel: 'Mit Autor' },
			{ ...bericht, id: 2, titel: 'Ohne Autor', autor: '' }
		]);
		render(BerichteListePage);
		await screen.findByText('Mit Autor');
		expect(screen.getByRole('columnheader', { name: /Autor/ })).toBeInTheDocument();
		const rows = screen.getAllByRole('row');
		const mit = rows.find((r) => within(r).queryByText('Mit Autor'))!;
		const ohne = rows.find((r) => within(r).queryByText('Ohne Autor'))!;
		expect(within(mit).getByText('Max Autor')).toBeInTheDocument();
		expect(within(ohne).queryByText('Max Autor')).not.toBeInTheDocument();
		expect(within(ohne).getAllByText('—').length).toBeGreaterThan(0);
	});
});
