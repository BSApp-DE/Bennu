import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import BerichtFormPage from '../../routes/verwaltung/berichte/[id]/+page.svelte';
import { goto } from '$app/navigation';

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
// RichTextEditor (Tiptap) braucht echtes DOM-Editing — hier durch ein Textarea ersetzt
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
import { toasts, toastFromError } from '$lib/stores/toast.svelte';

const LIGEN = [
	{ id: 1, name: 'Württembergliga' },
	{ id: 2, name: 'Badenliga' }
];

const bestehend = {
	autor: 'Max Autor',
	id: 5,
	titel: 'Auftakt',
	auszug: 'a',
	text: '<p>Hallo</p>',
	veroeffentlicht_am: '2026-11-08',
	bild_url: null as string | null,
	quelle: 'Aachener Zeitung',
	quelle_url: 'https://example.org/a',
	liga_id: 2,
	liga_name: 'Badenliga',
	erstellt_am: '2026-11-08T10:00:00Z',
	erstellt_von_name: 'Erika Muster',
	zuletzt_bearbeitet_von_name: 'Max Co' as string | null,
	zuletzt_bearbeitet_am: '2026-11-09T09:30:00Z'
};

function api(name: keyof typeof homepageApi) {
	return homepageApi[name] as unknown as ReturnType<typeof vi.fn>;
}

describe('Verwaltung Liga-Berichte — Formular', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		pageStore.id = 'neu';
		mockAuth.user = { ...mockAuth.user, is_staff: true };
		mockAuth.hasPermission.mockReturnValue(false);
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue(LIGEN);
		api('getLigaBerichteVerwaltung').mockResolvedValue([bestehend]);
	});

	async function ready() {
		render(BerichtFormPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return userEvent.setup();
	}

	it('zeigt den Urheberrechts-/Verantwortungs-Hinweis am Speichern-Button (DE)', async () => {
		await ready();
		const hinweis = screen.getByText(
			/Mit dem Speichern bestätigst Du, dass der Bericht keine Urheberrechte Dritter verletzt und Du die redaktionelle Verantwortung für den Inhalt übernimmst\./
		);
		expect(hinweis).toBeInTheDocument();
		// Hinweis steht direkt vor dem Speichern-Button
		const speichern = screen.getByRole('button', { name: /Speichern/ });
		expect(
			hinweis.compareDocumentPosition(speichern) & Node.DOCUMENT_POSITION_FOLLOWING
		).toBeTruthy();
	});

	it('legt einen neuen Bericht an und kehrt zur Liste zurück', async () => {
		api('createLigaBericht').mockResolvedValue(bestehend);
		const user = await ready();
		expect(screen.getByRole('heading', { name: 'Neuer Liga-Bericht' })).toBeInTheDocument();
		expect(screen.getByText(/nach dem ersten Speichern hinzufügen/)).toBeInTheDocument();
		expect(screen.queryByText(/Zuletzt bearbeitet von/)).not.toBeInTheDocument();
		await user.selectOptions(screen.getByLabelText('Liga'), '2');
		await user.type(screen.getByLabelText('Titel'), '  Neuer Titel  ');
		await user.type(screen.getByLabelText('Autor'), 'Max Autor');
		await user.type(screen.getByLabelText('Text'), '<p>Inhalt</p>');
		await user.type(screen.getByLabelText('Quelle (optional)'), ' AZ ');
		await user.type(screen.getByLabelText('Link zum Original (optional)'), 'https://example.org/x');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(homepageApi.createLigaBericht).toHaveBeenCalled());
		const [token, payload] = api('createLigaBericht').mock.calls[0];
		expect(token).toBe('token');
		expect(payload).toMatchObject({
			liga_id: 2,
			titel: 'Neuer Titel',
			text: '<p>Inhalt</p>',
			quelle: 'AZ',
			quelle_url: 'https://example.org/x'
		});
		expect(payload.veroeffentlicht_am).toMatch(/^\d{4}-\d{2}-\d{2}$/);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung/berichte'));
	});

	it('wählt bei genau einer Liga diese vor', async () => {
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([LIGEN[0]]);
		await ready();
		expect(screen.getByLabelText('Liga')).toHaveValue('1');
	});

	it('speichert nicht ohne Liga, Titel und Text', async () => {
		const user = await ready();
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeDisabled();
		await user.type(screen.getByLabelText('Titel'), 'Nur Titel');
		await user.type(screen.getByLabelText('Autor'), 'Max Autor');
		await user.type(screen.getByLabelText('Text'), 'x');
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeDisabled();
		await user.selectOptions(screen.getByLabelText('Liga'), '2');
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeEnabled();
		expect(homepageApi.createLigaBericht).not.toHaveBeenCalled();
	});

	it('lehnt Links ohne http/https ab', async () => {
		const user = await ready();
		await user.selectOptions(screen.getByLabelText('Liga'), '2');
		await user.type(screen.getByLabelText('Titel'), 'T');
		await user.type(screen.getByLabelText('Text'), 'x');
		await user.type(screen.getByLabelText('Link zum Original (optional)'), 'javascript:alert(1)');
		expect(
			screen.getByText('Der Link muss mit http:// oder https:// beginnen.')
		).toBeInTheDocument();
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeDisabled();
	});

	it('zeigt Backend-Fehler per Toast und bleibt auf der Seite', async () => {
		api('createLigaBericht').mockRejectedValue(new Error('422'));
		const user = await ready();
		await user.selectOptions(screen.getByLabelText('Liga'), '2');
		await user.type(screen.getByLabelText('Titel'), 'T');
		await user.type(screen.getByLabelText('Autor'), 'Max Autor');
		await user.type(screen.getByLabelText('Text'), 'x');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		expect(goto).not.toHaveBeenCalledWith('/verwaltung/berichte');
	});

	it('lädt und bearbeitet einen bestehenden Bericht und zeigt den letzten Bearbeiter', async () => {
		pageStore.id = '5';
		api('updateLigaBericht').mockResolvedValue({
			...bestehend,
			titel: 'Geändert',
			zuletzt_bearbeitet_von_name: 'Ich',
			zuletzt_bearbeitet_am: '2026-11-10T08:00:00Z'
		});
		const user = await ready();
		expect(screen.getByLabelText('Titel')).toHaveValue('Auftakt');
		expect(screen.getByLabelText('Liga')).toHaveValue('2');
		expect(screen.getByLabelText('Veröffentlichungsdatum')).toHaveValue('2026-11-08');
		expect(screen.getByLabelText('Quelle (optional)')).toHaveValue('Aachener Zeitung');
		expect(screen.getByText(/Zuletzt bearbeitet von Max Co am /)).toBeInTheDocument();
		await user.clear(screen.getByLabelText('Titel'));
		await user.type(screen.getByLabelText('Titel'), 'Geändert');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() =>
			expect(homepageApi.updateLigaBericht).toHaveBeenCalledWith(
				'token',
				5,
				expect.objectContaining({ titel: 'Geändert', liga_id: 2 })
			)
		);
		await waitFor(() => expect(toasts.success).toHaveBeenCalled());
		expect(await screen.findByText(/Zuletzt bearbeitet von Ich am /)).toBeInTheDocument();
	});

	it('zeigt „—“, wenn der letzte Bearbeiter gelöscht wurde', async () => {
		pageStore.id = '5';
		api('getLigaBerichteVerwaltung').mockResolvedValue([
			{ ...bestehend, zuletzt_bearbeitet_von_name: null }
		]);
		await ready();
		expect(screen.getByText(/Zuletzt bearbeitet von — am /)).toBeInTheDocument();
	});

	it('leitet bei unbekannter ID zur Liste um', async () => {
		pageStore.id = '999';
		render(BerichtFormPage);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung/berichte'));
	});

	it('lädt ein Bild hoch und zeigt die Vorschau', async () => {
		pageStore.id = '5';
		api('uploadLigaBerichtBild').mockResolvedValue({ bild_url: '/media/liga_berichte/a.webp' });
		const user = await ready();
		const file = new File(['x'], 'bild.png', { type: 'image/png' });
		await user.upload(document.querySelector('input[type="file"]') as HTMLInputElement, file);
		await waitFor(() =>
			expect(homepageApi.uploadLigaBerichtBild).toHaveBeenCalledWith('token', 5, file)
		);
		await waitFor(() =>
			expect((document.getElementById('bericht-bild-vorschau') as HTMLImageElement).src).toContain(
				'/media/liga_berichte/a.webp'
			)
		);
	});

	it('prüft Bildtyp und -größe vor dem Upload', async () => {
		pageStore.id = '5';
		const user = await ready();
		const input = document.querySelector('input[type="file"]') as HTMLInputElement;
		await userEvent
			.setup({ applyAccept: false })
			.upload(input, new File(['x'], 'a.pdf', { type: 'application/pdf' }));
		expect(toasts.error).toHaveBeenCalledWith(expect.stringContaining('Ungültiges Dateiformat'));
		const big = new File(['x'], 'big.png', { type: 'image/png' });
		Object.defineProperty(big, 'size', { value: 2 * 1024 * 1024 + 1 });
		await user.upload(input, big);
		expect(toasts.error).toHaveBeenCalledWith(expect.stringContaining('zu groß'));
		expect(homepageApi.uploadLigaBerichtBild).not.toHaveBeenCalled();
	});

	it('entfernt ein vorhandenes Bild', async () => {
		pageStore.id = '5';
		api('getLigaBerichteVerwaltung').mockResolvedValue([
			{ ...bestehend, bild_url: '/media/liga_berichte/a.webp' }
		]);
		api('deleteLigaBerichtBild').mockResolvedValue(undefined);
		const user = await ready();
		await user.click(screen.getByRole('button', { name: /Bild entfernen/ }));
		await waitFor(() => expect(homepageApi.deleteLigaBerichtBild).toHaveBeenCalledWith('token', 5));
		await waitFor(() => expect(document.getElementById('bericht-bild-vorschau')).toBeNull());
	});

	it('leitet Nutzer ohne Berechtigung um und lädt nichts', async () => {
		mockAuth.user = { ...mockAuth.user, is_staff: false };
		render(BerichtFormPage);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung'));
		expect(wettkampfApi.listLigen).not.toHaveBeenCalled();
	});

	it('erlaubt Ligaleiter (change_liga) das Anlegen', async () => {
		mockAuth.user = { ...mockAuth.user, is_staff: false };
		mockAuth.hasPermission.mockImplementation((p: string) => p === 'wettkampf.change_liga');
		await ready();
		expect(screen.getByRole('heading', { name: 'Neuer Liga-Bericht' })).toBeInTheDocument();
		expect(goto).not.toHaveBeenCalled();
	});
});
