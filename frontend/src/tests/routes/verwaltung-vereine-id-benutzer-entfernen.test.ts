import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import VereinFormPage from '../../routes/verwaltung/vereine/[id]/+page.svelte';
import { reactiveAuthMock } from '../mocks/authReactive.svelte';

// Tests für Issue #81: Bestätigungsabfrage vor „Zuweisung aufheben“.

vi.mock('$lib/stores/auth.svelte', async () => {
	const { reactiveAuthMock } = await import('../mocks/authReactive.svelte');
	return { auth: reactiveAuthMock };
});
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));

vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/'),
		params: { id: '5' },
		data: {},
		route: { id: null },
		status: 200,
		error: null,
		form: undefined,
		state: {}
	}),
	navigating: readable(null),
	updated: readable(false)
}));

vi.mock('$lib/api/vereinsverwaltung', () => ({
	vereineApi: {
		listRegionen: vi.fn(() => Promise.resolve([])),
		getVerein: vi.fn(),
		updateVerein: vi.fn(),
		createVerein: vi.fn(),
		uploadLogo: vi.fn(),
		deleteLogo: vi.fn(),
		listVereinBenutzer: vi.fn(() => Promise.resolve([])),
		addVereinBenutzer: vi.fn(),
		removeVereinBenutzer: vi.fn(),
		einladen: vi.fn(),
		listVereinEinladungen: vi.fn(() => Promise.resolve([])),
		widerrufeEinladung: vi.fn()
	}
}));
vi.mock('$lib/api/wettkampf', () => ({
	wettkampfApi: {
		listMannschaften: vi.fn(() => Promise.resolve([])),
		listDisziplinen: vi.fn(() => Promise.resolve([])),
		createMannschaft: vi.fn(),
		deleteMannschaft: vi.fn()
	}
}));

import { vereineApi } from '$lib/api/vereinsverwaltung';
import { wettkampfApi } from '$lib/api/wettkampf';
import { toastFromError } from '$lib/stores/toast.svelte';

const VEREIN = {
	id: 5,
	name: 'TV Test',
	identifier: 'tvtest01',
	region_id: 1,
	region_name: 'Testregion',
	region_kuerzel_volles: 'tv',
	website: '',
	description: '',
	email: '',
	gegruendet: null,
	logo_url: null
};

const BENUTZER = {
	id: 7,
	username: 'maxm',
	email: 'max@example.de',
	groups: ['Sportleiter']
};

describe('Vereinsdetail — Zuweisung aufheben mit Bestätigung (Issue #81)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		reactiveAuthMock.initialized = true;
		reactiveAuthMock.accessToken = 'token';
		reactiveAuthMock.hasPermission = vi.fn(() => true);
		reactiveAuthMock.user = {
			id: 1,
			is_staff: true,
			username: 'staff',
			email: 'staff@test.de',
			groups: [],
			permissions: []
		};
		(vereineApi.getVerein as ReturnType<typeof vi.fn>).mockResolvedValue(VEREIN);
		(vereineApi.listRegionen as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(vereineApi.listVereinBenutzer as ReturnType<typeof vi.fn>).mockResolvedValue([BENUTZER]);
		(vereineApi.listVereinEinladungen as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([]);
	});

	async function openModal() {
		render(VereinFormPage);
		const button = await screen.findByTitle('Zuweisung aufheben');
		await fireEvent.click(button);
		return await screen.findByText(/wirklich aufheben/);
	}

	it('X öffnet Bestätigung ohne API-Call und nennt Benutzer, Rolle und Verein', async () => {
		const msg = await openModal();
		expect(vereineApi.removeVereinBenutzer).not.toHaveBeenCalled();
		expect(msg.textContent).toContain('maxm');
		expect(msg.textContent).toContain('Sportleiter');
		expect(msg.textContent).toContain('TV Test');
	});

	it('Enter direkt nach dem Öffnen bestätigt nicht', async () => {
		await openModal();
		await fireEvent.keyDown(document.body, { key: 'Enter' });
		await fireEvent.keyUp(document.body, { key: 'Enter' });
		expect(vereineApi.removeVereinBenutzer).not.toHaveBeenCalled();
		const confirm = screen.getAllByRole('button', { name: /Zuweisung aufheben/ }).pop()!;
		expect(confirm).not.toHaveFocus();
	});

	it('Abbrechen schließt ohne API-Call', async () => {
		await openModal();
		await fireEvent.click(screen.getByRole('button', { name: /Abbrechen/ }));
		expect(vereineApi.removeVereinBenutzer).not.toHaveBeenCalled();
		expect(screen.getByText('maxm')).toBeInTheDocument();
	});

	it('Bestätigen ruft DELETE auf und entfernt Benutzer aus der Liste', async () => {
		(vereineApi.removeVereinBenutzer as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
		await openModal();
		const confirm = screen.getAllByRole('button', { name: /Zuweisung aufheben/ }).pop()!;
		await fireEvent.click(confirm);
		await waitFor(() =>
			expect(vereineApi.removeVereinBenutzer).toHaveBeenCalledWith('token', 5, 7)
		);
		await waitFor(() => expect(screen.queryByText('maxm')).not.toBeInTheDocument());
	});

	it('API-Fehler zeigt Toast und schließt die Bestätigung', async () => {
		const err = new Error('boom');
		(vereineApi.removeVereinBenutzer as ReturnType<typeof vi.fn>).mockRejectedValue(err);
		await openModal();
		const confirm = screen.getAllByRole('button', { name: /Zuweisung aufheben/ }).pop()!;
		await fireEvent.click(confirm);
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		await waitFor(() => expect(screen.queryByText(/wirklich aufheben/)).not.toBeInTheDocument());
		expect(screen.getByText('maxm')).toBeInTheDocument();
	});
});
