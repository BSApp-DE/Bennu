import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import BerichteVerwaltungPage from '../../routes/verwaltung/berichte/+page.svelte';
import { goto } from '$app/navigation';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { id: 1, is_staff: true, username: 'admin', email: 'a@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn((_p: string) => false),
	hasGroup: vi.fn(() => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/homepage', () => ({
	homepageApi: { getLigaBerichteVerwaltung: vi.fn(), deleteLigaBericht: vi.fn() }
}));

import { homepageApi } from '$lib/api/homepage';
import { toasts, toastFromError } from '$lib/stores/toast.svelte';

const iso = (offsetTage: number) => {
	const d = new Date();
	d.setDate(d.getDate() + offsetTage);
	return d.toLocaleDateString('sv-SE');
};

const basis = {
	auszug: 'a',
	text: '<p>a</p>',
	bild_url: null,
	quelle: '',
	quelle_url: '',
	erstellt_am: '2026-11-01T10:00:00Z',
	erstellt_von_name: 'Erika',
	zuletzt_bearbeitet_am: '2026-11-02T09:30:00Z'
};

const berichte = [
	{
		...basis,
		id: 1,
		titel: 'Auftakt in Ditzingen',
		liga_id: 1,
		liga_name: 'Württembergliga',
		veroeffentlicht_am: iso(-3),
		zuletzt_bearbeitet_von_name: 'Erika Muster'
	},
	{
		...basis,
		id: 2,
		titel: 'Vorschau Tag 2',
		liga_id: 2,
		liga_name: 'Badenliga',
		veroeffentlicht_am: iso(5),
		zuletzt_bearbeitet_von_name: null
	}
];

function api(name: keyof typeof homepageApi) {
	return homepageApi[name] as unknown as ReturnType<typeof vi.fn>;
}

describe('Verwaltung Liga-Berichte — Übersicht', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		localStorage.clear();
		sessionStorage.clear();
		mockAuth.user = {
			id: 1,
			is_staff: true,
			username: 'admin',
			email: 'a@b.de',
			groups: [],
			permissions: []
		};
		mockAuth.hasPermission.mockReturnValue(false);
		api('getLigaBerichteVerwaltung').mockResolvedValue(berichte);
	});

	it('zeigt die Berichte mit Liga, Status und letztem Bearbeiter', async () => {
		render(BerichteVerwaltungPage);
		expect(await screen.findByText('Auftakt in Ditzingen')).toBeInTheDocument();
		expect(homepageApi.getLigaBerichteVerwaltung).toHaveBeenCalledWith('token');
		const rows = screen.getAllByRole('row');
		const r1 = rows.find((r) => within(r).queryByText('Auftakt in Ditzingen'))!;
		const r2 = rows.find((r) => within(r).queryByText('Vorschau Tag 2'))!;
		expect(within(r1).getByText('Württembergliga')).toBeInTheDocument();
		expect(within(r1).getByText('veröffentlicht')).toBeInTheDocument();
		expect(within(r1).getByText(/Erika Muster, /)).toBeInTheDocument();
		expect(within(r2).getByText('geplant')).toBeInTheDocument();
		// Name null (User gelöscht) → Gedankenstrich
		expect(within(r2).getByText(/^—, /)).toBeInTheDocument();
	});

	it('filtert nach Liga', async () => {
		const user = userEvent.setup();
		render(BerichteVerwaltungPage);
		await screen.findByText('Auftakt in Ditzingen');
		await user.selectOptions(screen.getByLabelText('Liga'), '2');
		expect(screen.queryByText('Auftakt in Ditzingen')).not.toBeInTheDocument();
		expect(screen.getByText('Vorschau Tag 2')).toBeInTheDocument();
	});

	it('zeigt keinen Liga-Filter bei nur einer Liga', async () => {
		api('getLigaBerichteVerwaltung').mockResolvedValue([berichte[0]]);
		render(BerichteVerwaltungPage);
		await screen.findByText('Auftakt in Ditzingen');
		expect(screen.queryByLabelText('Liga')).not.toBeInTheDocument();
	});

	it('lässt Ligaleiter (change_liga) die Seite sehen', async () => {
		mockAuth.user = { ...mockAuth.user, is_staff: false };
		mockAuth.hasPermission.mockImplementation((p: string) => p === 'wettkampf.change_liga');
		render(BerichteVerwaltungPage);
		expect(await screen.findByText('Auftakt in Ditzingen')).toBeInTheDocument();
		expect(goto).not.toHaveBeenCalled();
	});

	it('leitet Nutzer ohne Berechtigung zur Verwaltung um und lädt nichts', async () => {
		mockAuth.user = { ...mockAuth.user, is_staff: false };
		render(BerichteVerwaltungPage);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung'));
		expect(homepageApi.getLigaBerichteVerwaltung).not.toHaveBeenCalled();
	});

	it('verlinkt Anlegen und Bearbeiten', async () => {
		render(BerichteVerwaltungPage);
		await screen.findByText('Auftakt in Ditzingen');
		expect(screen.getByRole('link', { name: /Neuer Bericht/ })).toHaveAttribute(
			'href',
			'/verwaltung/berichte/neu'
		);
		expect(document.getElementById('edit-bericht-1')).toHaveAttribute(
			'href',
			'/verwaltung/berichte/1'
		);
	});

	it('löscht nach Bestätigung', async () => {
		api('deleteLigaBericht').mockResolvedValue(undefined);
		const user = userEvent.setup();
		render(BerichteVerwaltungPage);
		await screen.findByText('Auftakt in Ditzingen');
		await user.click(document.getElementById('delete-bericht-1')!);
		expect(await screen.findByText(/Auftakt in Ditzingen“ wirklich gelöscht/)).toBeInTheDocument();
		await user.click(screen.getByRole('button', { name: /^(Löschen|Bestätigen|Ja)/ }));
		await waitFor(() => expect(homepageApi.deleteLigaBericht).toHaveBeenCalledWith('token', 1));
		await waitFor(() => expect(toasts.success).toHaveBeenCalledWith('Bericht gelöscht.'));
		expect(screen.queryByText('Auftakt in Ditzingen')).not.toBeInTheDocument();
	});

	it('zeigt Ladefehler per Toast', async () => {
		api('getLigaBerichteVerwaltung').mockRejectedValue(new Error('boom'));
		render(BerichteVerwaltungPage);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
	});
});
