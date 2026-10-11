import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import NewsVerwaltungPage from '../../routes/verwaltung/news/+page.svelte';
import { goto } from '$app/navigation';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { id: 1, is_staff: true, username: 'admin', email: 'a@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn(() => false),
	hasGroup: vi.fn(() => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/homepage', () => ({
	homepageApi: { getNewsVerwaltung: vi.fn(), deleteNews: vi.fn() }
}));

import { homepageApi } from '$lib/api/homepage';
import { toasts, toastFromError } from '$lib/stores/toast.svelte';

const heute = new Date();
const iso = (offsetTage: number) => {
	const d = new Date(heute);
	d.setDate(d.getDate() + offsetTage);
	return d.toLocaleDateString('sv-SE');
};

const beitraege = [
	{
		id: 1,
		titel: 'Saisonstart',
		auszug: 'a',
		text: '<p>a</p>',
		veroeffentlicht_am: iso(-3),
		bild_url: null,
		erstellt_am: '2026-10-01T10:00:00Z'
	},
	{
		id: 2,
		titel: 'Sommerfest',
		auszug: 'b',
		text: '<p>b</p>',
		veroeffentlicht_am: iso(5),
		bild_url: null,
		erstellt_am: '2026-10-01T10:00:00Z'
	}
];

describe('Verwaltung News — Übersicht', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		localStorage.clear();
		mockAuth.user = {
			id: 1,
			is_staff: true,
			username: 'admin',
			email: 'a@b.de',
			groups: [],
			permissions: []
		};
		(homepageApi.getNewsVerwaltung as ReturnType<typeof vi.fn>).mockResolvedValue(beitraege);
	});

	it('zeigt Spinner, dann die Beiträge mit Status veröffentlicht/geplant', async () => {
		render(NewsVerwaltungPage);
		expect(screen.getByRole('status')).toBeInTheDocument();
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(homepageApi.getNewsVerwaltung).toHaveBeenCalledWith('token');
		const zeileAlt = screen.getByText('Saisonstart').closest('tr')!;
		const zeileZukunft = screen.getByText('Sommerfest').closest('tr')!;
		expect(within(zeileAlt).getByText('veröffentlicht')).toBeInTheDocument();
		expect(within(zeileZukunft).getByText('geplant')).toBeInTheDocument();
	});

	it('verlinkt Neu und Bearbeiten', async () => {
		render(NewsVerwaltungPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByRole('link', { name: /Neuer Beitrag/ })).toHaveAttribute(
			'href',
			'/verwaltung/news/neu'
		);
		expect(document.getElementById('edit-news-1')).toHaveAttribute('href', '/verwaltung/news/1');
	});

	it('löscht nach Bestätigung', async () => {
		(homepageApi.deleteNews as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
		const user = userEvent.setup();
		render(NewsVerwaltungPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		await user.click(document.getElementById('delete-news-1')!);
		const dialog = await screen.findByRole('dialog');
		expect(within(dialog).getByText(/Saisonstart/)).toBeInTheDocument();
		await user.click(within(dialog).getByRole('button', { name: 'Löschen' }));
		await waitFor(() => expect(homepageApi.deleteNews).toHaveBeenCalledWith('token', 1));
		await waitFor(() => expect(screen.queryByText('Saisonstart')).not.toBeInTheDocument());
		expect(toasts.success).toHaveBeenCalled();
		expect(screen.getByText('Sommerfest')).toBeInTheDocument();
	});

	it('löscht nichts beim Abbrechen', async () => {
		const user = userEvent.setup();
		render(NewsVerwaltungPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		await user.click(document.getElementById('delete-news-1')!);
		const dialog = await screen.findByRole('dialog');
		await user.click(within(dialog).getByRole('button', { name: /Abbrechen/ }));
		expect(homepageApi.deleteNews).not.toHaveBeenCalled();
		expect(screen.getByText('Saisonstart')).toBeInTheDocument();
	});

	it('meldet Löschfehler per Toast und behält den Beitrag', async () => {
		(homepageApi.deleteNews as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('403'));
		const user = userEvent.setup();
		render(NewsVerwaltungPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		await user.click(document.getElementById('delete-news-1')!);
		const dialog = await screen.findByRole('dialog');
		await user.click(within(dialog).getByRole('button', { name: 'Löschen' }));
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		expect(screen.getByText('Saisonstart')).toBeInTheDocument();
	});

	it('meldet Ladefehler per Toast', async () => {
		(homepageApi.getNewsVerwaltung as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('x'));
		render(NewsVerwaltungPage);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
	});

	it('leitet Nicht-Admins auf /verwaltung um und lädt nichts', async () => {
		mockAuth.user = { ...mockAuth.user, is_staff: false };
		render(NewsVerwaltungPage);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung'));
		expect(homepageApi.getNewsVerwaltung).not.toHaveBeenCalled();
	});
});
