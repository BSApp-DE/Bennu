import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import AboutFormPage from '../../routes/verwaltung/about/[id]/+page.svelte';
import { goto } from '$app/navigation';
import { APIError } from '$lib/api/client';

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
	homepageApi: { getAboutEntry: vi.fn(), createAbout: vi.fn(), updateAbout: vi.fn() }
}));

import { homepageApi } from '$lib/api/homepage';
import { toasts, toastFromError } from '$lib/stores/toast.svelte';

const bestehend = {
	id: 5,
	date: '2024-03-12',
	title: 'Neuer Anfang',
	text: '<p>Hallo</p>',
	display: 'year'
};

function api<K extends keyof typeof homepageApi>(name: K) {
	return homepageApi[name] as unknown as ReturnType<typeof vi.fn>;
}

describe('Verwaltung Über uns — Formular', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		pageStore.id = 'neu';
		mockAuth.user = { ...mockAuth.user, is_staff: true };
		api('getAboutEntry').mockResolvedValue(bestehend);
	});

	async function ready() {
		render(AboutFormPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return userEvent.setup();
	}

	it('legt einen neuen Eintrag an und kehrt zur Liste zurück', async () => {
		api('createAbout').mockResolvedValue(bestehend);
		const user = await ready();
		expect(screen.getByRole('heading', { name: 'Neuer Zeitstrahl-Eintrag' })).toBeInTheDocument();
		await user.type(screen.getByLabelText('Titel'), '  Neuer Titel  ');
		await user.type(screen.getByLabelText('Text'), '<p>Inhalt</p>');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(homepageApi.createAbout).toHaveBeenCalled());
		const [token, payload] = api('createAbout').mock.calls[0];
		expect(token).toBe('token');
		expect(payload.title).toBe('Neuer Titel');
		expect(payload.text).toBe('<p>Inhalt</p>');
		expect(payload.date).toMatch(/^\d{4}-\d{2}-\d{2}$/);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung/about'));
	});

	it('speichert nicht ohne Titel und Text', async () => {
		const user = await ready();
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeDisabled();
		await user.type(screen.getByLabelText('Titel'), 'Nur Titel');
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeDisabled();
		expect(homepageApi.createAbout).not.toHaveBeenCalled();
	});

	it('zeigt Backend-Fehler per Toast und bleibt auf der Seite', async () => {
		api('createAbout').mockRejectedValue(new Error('422'));
		const user = await ready();
		await user.type(screen.getByLabelText('Titel'), 'T');
		await user.type(screen.getByLabelText('Text'), 'x');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		expect(goto).not.toHaveBeenCalledWith('/verwaltung/about');
	});

	it('lädt und bearbeitet einen bestehenden Eintrag', async () => {
		pageStore.id = '5';
		api('updateAbout').mockResolvedValue({ ...bestehend, title: 'Geändert' });
		const user = await ready();
		expect(homepageApi.getAboutEntry).toHaveBeenCalledWith('token', 5);
		expect(screen.getByLabelText('Titel')).toHaveValue('Neuer Anfang');
		expect(screen.getByLabelText('Datum')).toHaveValue('2024-03-12');
		await user.clear(screen.getByLabelText('Titel'));
		await user.type(screen.getByLabelText('Titel'), 'Geändert');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() =>
			expect(homepageApi.updateAbout).toHaveBeenCalledWith(
				'token',
				5,
				expect.objectContaining({ title: 'Geändert', date: '2024-03-12' })
			)
		);
		await waitFor(() => expect(toasts.success).toHaveBeenCalled());
	});

	it('leitet bei unbekannter ID (404) zur Liste um', async () => {
		pageStore.id = '999';
		api('getAboutEntry').mockRejectedValue(new APIError(404, 'nicht gefunden'));
		await ready();
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung/about'));
	});

	it('leitet Nicht-Admins um', async () => {
		mockAuth.user = { ...mockAuth.user, is_staff: false };
		render(AboutFormPage);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung'));
		expect(homepageApi.getAboutEntry).not.toHaveBeenCalled();
	});
});
