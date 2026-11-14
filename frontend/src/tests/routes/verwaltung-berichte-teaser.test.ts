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

import { homepageApi } from '$lib/api/homepage';
import { wettkampfApi } from '$lib/api/wettkampf';

const bestehend = {
	autor: 'Max Autor',
	id: 5,
	titel: 'Auftakt',
	auszug: 'Gespeicherter Teaser',
	teaser: 'Gespeicherter Teaser',
	text: '<p>Hallo</p>',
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

function api(name: keyof typeof homepageApi) {
	return homepageApi[name] as unknown as ReturnType<typeof vi.fn>;
}

describe('Verwaltung Liga-Berichte — Teaser (Issue #156)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		pageStore.id = 'neu';
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 1, name: 'Württembergliga' }
		]);
		api('getLigaBerichteVerwaltung').mockResolvedValue([bestehend]);
	});

	async function ready() {
		render(BerichtFormPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return userEvent.setup();
	}

	async function fuelleMussfelder(user: ReturnType<typeof userEvent.setup>) {
		await user.type(screen.getByLabelText('Titel'), 'T');
		await user.type(screen.getByLabelText('Autor'), 'Max Autor');
		await user.type(screen.getByLabelText('Text'), 'x');
	}

	it('zeigt das optionale Feld mit Hinweis und Zähler 0 / 250', async () => {
		await ready();
		const feld = screen.getByLabelText('Teaser (optional)');
		expect(feld).toHaveAttribute('maxlength', '250');
		expect(screen.getByText(/Ohne Teaser werden die ersten Zeichen/)).toBeInTheDocument();
		expect(screen.getByText('0 / 250')).toBeInTheDocument();
	});

	it('zählt mit und sendet den getrimmten Teaser beim Anlegen', async () => {
		api('createLigaBericht').mockResolvedValue(bestehend);
		const user = await ready();
		await fuelleMussfelder(user);
		await user.type(screen.getByLabelText('Teaser (optional)'), '  Kurzer Anreiz  ');
		expect(screen.getByText('17 / 250')).toBeInTheDocument();
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(homepageApi.createLigaBericht).toHaveBeenCalled());
		expect(api('createLigaBericht').mock.calls[0][1].teaser).toBe('Kurzer Anreiz');
	});

	it('speichert ohne Teaser (optional) mit leerem String', async () => {
		api('createLigaBericht').mockResolvedValue(bestehend);
		const user = await ready();
		await fuelleMussfelder(user);
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(homepageApi.createLigaBericht).toHaveBeenCalled());
		expect(api('createLigaBericht').mock.calls[0][1].teaser).toBe('');
	});

	it('lädt den Teaser beim Bearbeiten und sendet beim Leeren einen leeren String', async () => {
		pageStore.id = '5';
		api('updateLigaBericht').mockResolvedValue({ ...bestehend, teaser: '' });
		const user = await ready();
		const feld = screen.getByLabelText('Teaser (optional)');
		expect(feld).toHaveValue('Gespeicherter Teaser');
		expect(screen.getByText('20 / 250')).toBeInTheDocument();
		await user.clear(feld);
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() =>
			expect(homepageApi.updateLigaBericht).toHaveBeenCalledWith(
				'token',
				5,
				expect.objectContaining({ teaser: '' })
			)
		);
		await waitFor(() => expect(screen.getByLabelText('Teaser (optional)')).toHaveValue(''));
		expect(screen.getByText('0 / 250')).toBeInTheDocument();
	});

	it('übernimmt die Teaser-Bereinigung des Servers aus der Update-Antwort', async () => {
		pageStore.id = '5';
		api('updateLigaBericht').mockResolvedValue({ ...bestehend, teaser: 'Bereinigt' });
		const user = await ready();
		await user.type(screen.getByLabelText('Teaser (optional)'), ' <b>x</b>');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() =>
			expect(screen.getByLabelText('Teaser (optional)')).toHaveValue('Bereinigt')
		);
	});

	it('setzt den Teaser beim Wechsel auf „neu“ zurück', async () => {
		pageStore.id = '5';
		const { unmount } = render(BerichtFormPage);
		await waitFor(() =>
			expect(screen.getByLabelText('Teaser (optional)')).toHaveValue('Gespeicherter Teaser')
		);
		unmount();
		pageStore.id = 'neu';
		await ready();
		expect(screen.getByLabelText('Teaser (optional)')).toHaveValue('');
	});
});
