import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import NewsFormPage from '../../routes/verwaltung/news/[id]/+page.svelte';
import { goto } from '$app/navigation';

const pageStore = vi.hoisted(() => ({ id: 'neu' }));
const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { id: 1, is_staff: true, username: 'admin', email: 'a@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn(() => false),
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
// RichTextEditor (Tiptap) braucht echtes DOM-Editing — hier durch ein Textarea ersetzt
vi.mock('$lib/components/RichTextEditor.svelte', async () => ({
	default: (await import('./RichTextEditorStub.svelte')).default
}));
vi.mock('$lib/api/homepage', () => ({
	homepageApi: {
		getNewsVerwaltung: vi.fn(),
		createNews: vi.fn(),
		updateNews: vi.fn(),
		uploadNewsBild: vi.fn(),
		deleteNewsBild: vi.fn()
	}
}));

import { homepageApi } from '$lib/api/homepage';
import { toasts, toastFromError } from '$lib/stores/toast.svelte';

const bestehend = {
	id: 5,
	titel: 'Saisonstart',
	auszug: 'a',
	text: '<p>Hallo</p>',
	veroeffentlicht_am: '2026-10-01',
	bild_url: null as string | null,
	erstellt_am: '2026-10-01T10:00:00Z'
};

function api<K extends keyof typeof homepageApi>(name: K) {
	return homepageApi[name] as unknown as ReturnType<typeof vi.fn>;
}

describe('Verwaltung News — Formular', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		pageStore.id = 'neu';
		mockAuth.user = { ...mockAuth.user, is_staff: true };
		api('getNewsVerwaltung').mockResolvedValue([bestehend]);
	});

	async function ready() {
		render(NewsFormPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return userEvent.setup();
	}

	it('legt einen neuen Beitrag an und kehrt zur Liste zurück', async () => {
		api('createNews').mockResolvedValue(bestehend);
		const user = await ready();
		expect(screen.getByRole('heading', { name: 'Neuer News-Beitrag' })).toBeInTheDocument();
		expect(screen.getByText(/nach dem ersten Speichern hinzufügen/)).toBeInTheDocument();
		await user.type(screen.getByLabelText('Titel'), '  Neuer Titel  ');
		await user.type(screen.getByLabelText('Text'), '<p>Inhalt</p>');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(homepageApi.createNews).toHaveBeenCalled());
		const [token, payload] = api('createNews').mock.calls[0];
		expect(token).toBe('token');
		expect(payload.titel).toBe('Neuer Titel');
		expect(payload.text).toBe('<p>Inhalt</p>');
		expect(payload.veroeffentlicht_am).toMatch(/^\d{4}-\d{2}-\d{2}$/);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung/news'));
	});

	it('speichert nicht ohne Titel und Text', async () => {
		const user = await ready();
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeDisabled();
		await user.type(screen.getByLabelText('Titel'), 'Nur Titel');
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeDisabled();
		expect(homepageApi.createNews).not.toHaveBeenCalled();
	});

	it('zeigt Backend-Fehler (422) per Toast und bleibt auf der Seite', async () => {
		api('createNews').mockRejectedValue(new Error('422'));
		const user = await ready();
		await user.type(screen.getByLabelText('Titel'), 'T');
		await user.type(screen.getByLabelText('Text'), 'x');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		expect(goto).not.toHaveBeenCalledWith('/verwaltung/news');
	});

	it('lädt und bearbeitet einen bestehenden Beitrag', async () => {
		pageStore.id = '5';
		api('updateNews').mockResolvedValue({ ...bestehend, titel: 'Geändert' });
		const user = await ready();
		expect(screen.getByLabelText('Titel')).toHaveValue('Saisonstart');
		expect(screen.getByLabelText('Veröffentlichungsdatum')).toHaveValue('2026-10-01');
		await user.clear(screen.getByLabelText('Titel'));
		await user.type(screen.getByLabelText('Titel'), 'Geändert');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() =>
			expect(homepageApi.updateNews).toHaveBeenCalledWith(
				'token',
				5,
				expect.objectContaining({ titel: 'Geändert', veroeffentlicht_am: '2026-10-01' })
			)
		);
		await waitFor(() => expect(toasts.success).toHaveBeenCalled());
	});

	it('leitet bei unbekannter ID zur Liste um', async () => {
		pageStore.id = '999';
		render(NewsFormPage);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung/news'));
	});

	it('lädt ein Bild hoch und zeigt die Vorschau', async () => {
		pageStore.id = '5';
		api('uploadNewsBild').mockResolvedValue({ bild_url: '/media/news/a.webp' });
		const user = await ready();
		const file = new File(['x'], 'bild.png', { type: 'image/png' });
		await user.upload(document.querySelector('input[type="file"]') as HTMLInputElement, file);
		await waitFor(() => expect(homepageApi.uploadNewsBild).toHaveBeenCalledWith('token', 5, file));
		await waitFor(() =>
			expect((document.getElementById('news-bild-vorschau') as HTMLImageElement).src).toContain(
				'/media/news/a.webp'
			)
		);
	});

	it('weist zu große Bilder clientseitig ab', async () => {
		pageStore.id = '5';
		const user = await ready();
		const big = new File([new Uint8Array(2 * 1024 * 1024 + 1)], 'gross.png', {
			type: 'image/png'
		});
		await user.upload(document.querySelector('input[type="file"]') as HTMLInputElement, big);
		await waitFor(() => expect(toasts.error).toHaveBeenCalledWith(expect.stringMatching(/2 MB/)));
		expect(homepageApi.uploadNewsBild).not.toHaveBeenCalled();
	});

	it('weist falsche Dateitypen clientseitig ab', async () => {
		pageStore.id = '5';
		const user = await ready();
		const pdf = new File(['x'], 'a.pdf', { type: 'application/pdf' });
		const input = document.querySelector('input[type="file"]') as HTMLInputElement;
		// userEvent filtert per accept-Attribut — daher applyAccept abschalten
		const u = userEvent.setup({ applyAccept: false });
		await u.upload(input, pdf);
		await waitFor(() => expect(toasts.error).toHaveBeenCalled());
		expect(homepageApi.uploadNewsBild).not.toHaveBeenCalled();
		void user;
	});

	it('entfernt ein vorhandenes Bild', async () => {
		pageStore.id = '5';
		api('getNewsVerwaltung').mockResolvedValue([{ ...bestehend, bild_url: '/media/news/a.webp' }]);
		api('deleteNewsBild').mockResolvedValue(undefined);
		const user = await ready();
		await user.click(screen.getByRole('button', { name: /Bild entfernen/ }));
		await waitFor(() => expect(homepageApi.deleteNewsBild).toHaveBeenCalledWith('token', 5));
		await waitFor(() => expect(document.getElementById('news-bild-vorschau')).toBeNull());
	});

	it('leitet Nicht-Admins um', async () => {
		mockAuth.user = { ...mockAuth.user, is_staff: false };
		render(NewsFormPage);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung'));
		expect(homepageApi.getNewsVerwaltung).not.toHaveBeenCalled();
	});
});
