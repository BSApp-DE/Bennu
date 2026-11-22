import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import AboutVerwaltungPage from '../../routes/verwaltung/about/+page.svelte';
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
	homepageApi: { getAboutVerwaltung: vi.fn(), deleteAbout: vi.fn() }
}));

import { homepageApi } from '$lib/api/homepage';
import { toasts, toastFromError } from '$lib/stores/toast.svelte';

const eintraege = [
	{ id: 1, date: '2024-03-12', title: 'Neuer Anfang', text: '<p>a</p>', display: 'year' },
	{ id: 2, date: '2019-06-01', title: 'Die Idee', text: '<p>b</p>', display: 'year' }
];

describe('Verwaltung Über uns — Übersicht', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		localStorage.clear();
		mockAuth.user = { ...mockAuth.user, is_staff: true };
		(homepageApi.getAboutVerwaltung as ReturnType<typeof vi.fn>).mockResolvedValue(eintraege);
	});

	async function ready() {
		render(AboutVerwaltungPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return userEvent.setup();
	}

	it('zeigt Spinner, dann die Einträge mit vollem Datum', async () => {
		render(AboutVerwaltungPage);
		expect(screen.getByRole('status')).toBeInTheDocument();
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(homepageApi.getAboutVerwaltung).toHaveBeenCalledWith('token');
		expect(
			within(screen.getByText('Neuer Anfang').closest('tr')!).getByText('12.03.2024')
		).toBeTruthy();
		expect(screen.getByText('Die Idee')).toBeInTheDocument();
	});

	it('verlinkt Neu und Bearbeiten', async () => {
		await ready();
		expect(screen.getByRole('link', { name: /Neuer Eintrag/ })).toHaveAttribute(
			'href',
			'/verwaltung/about/neu'
		);
		expect(document.getElementById('edit-about-1')).toHaveAttribute('href', '/verwaltung/about/1');
	});

	it('löscht nach Bestätigung', async () => {
		(homepageApi.deleteAbout as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
		const user = await ready();
		await user.click(document.getElementById('delete-about-1')!);
		const dialog = await screen.findByRole('dialog');
		expect(within(dialog).getByText(/Neuer Anfang/)).toBeInTheDocument();
		await user.click(within(dialog).getByRole('button', { name: 'Löschen' }));
		await waitFor(() => expect(homepageApi.deleteAbout).toHaveBeenCalledWith('token', 1));
		await waitFor(() => expect(screen.queryByText('Neuer Anfang')).not.toBeInTheDocument());
		expect(toasts.success).toHaveBeenCalled();
		expect(screen.getByText('Die Idee')).toBeInTheDocument();
	});

	it('löscht nichts beim Abbrechen', async () => {
		const user = await ready();
		await user.click(document.getElementById('delete-about-1')!);
		const dialog = await screen.findByRole('dialog');
		await user.click(within(dialog).getByRole('button', { name: /Abbrechen/ }));
		expect(homepageApi.deleteAbout).not.toHaveBeenCalled();
		expect(screen.getByText('Neuer Anfang')).toBeInTheDocument();
	});

	it('meldet Löschfehler per Toast und behält den Eintrag', async () => {
		(homepageApi.deleteAbout as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('403'));
		const user = await ready();
		await user.click(document.getElementById('delete-about-1')!);
		const dialog = await screen.findByRole('dialog');
		await user.click(within(dialog).getByRole('button', { name: 'Löschen' }));
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		expect(screen.getByText('Neuer Anfang')).toBeInTheDocument();
	});

	it('meldet Ladefehler per Toast', async () => {
		(homepageApi.getAboutVerwaltung as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('x'));
		render(AboutVerwaltungPage);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
	});

	it('leitet Nicht-Admins auf /verwaltung um und lädt nichts', async () => {
		mockAuth.user = { ...mockAuth.user, is_staff: false };
		render(AboutVerwaltungPage);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung'));
		expect(homepageApi.getAboutVerwaltung).not.toHaveBeenCalled();
	});
});
