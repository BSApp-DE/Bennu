import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import MitgliedPage from '../../routes/verwaltung/mitglieder/[id]/+page.svelte';
import { reactiveAuthMock } from '../mocks/authReactive.svelte';
import { APIError } from '$lib/api/client';

// Tests für Issue #94: zweiter DSGVO-Löschschritt „Vollständig anonymisieren“ (Backend: Issue #92).

vi.mock('$lib/stores/auth.svelte', async () => {
	const { reactiveAuthMock } = await import('../mocks/authReactive.svelte');
	return { auth: reactiveAuthMock };
});
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn(), warning: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/'),
		params: { id: '7' },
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
		listVereine: vi.fn(),
		getMitglied: vi.fn(),
		updateMitglied: vi.fn(),
		createMitglied: vi.fn(),
		anonymisiereMitglied: vi.fn(),
		uploadMitgliedFoto: vi.fn(),
		deleteMitgliedFoto: vi.fn()
	}
}));

import { vereineApi } from '$lib/api/vereinsverwaltung';
import { toasts, toastFromError } from '$lib/stores/toast.svelte';

const VEREIN = {
	id: 3,
	name: 'TV Test',
	identifier: 'tvtest',
	region_id: 1,
	region_name: 'R',
	region_kuerzel_volles: 'r',
	website: '',
	description: '',
	email: '',
	gegruendet: null,
	logo_url: null
};

const NORMAL = {
	id: 7,
	vorname: 'Hans',
	nachname: 'Muster',
	geburtsjahr: 1980,
	nationalitaet: 'DE',
	mitgliedsnummer: 'tvtest123',
	verein_id: 3,
	verein_name: 'TV Test',
	beitrittsdatum: '2020-01-01',
	bio: '',
	foto_url: null,
	user_id: null,
	dsgvo_geloescht_am: null,
	vollstaendig_anonymisiert_am: null
};
const SCHRITT1 = {
	...NORMAL,
	geburtsjahr: 1900,
	nationalitaet: 'XX',
	mitgliedsnummer: 'DSGVO-7',
	dsgvo_geloescht_am: '2026-10-05T10:00:00Z'
};
const SCHRITT2 = {
	...SCHRITT1,
	vorname: 'Anonym',
	nachname: '[DSGVO-gelöscht]',
	vollstaendig_anonymisiert_am: '2026-10-05T11:00:00Z'
};

const mocked = (fn: unknown) => fn as ReturnType<typeof vi.fn>;

function setUser(opts: { staff: boolean; delete?: boolean }) {
	reactiveAuthMock.user = {
		id: 1,
		is_staff: opts.staff,
		username: 'u',
		email: 'u@test.de',
		groups: [],
		permissions: []
	};
	// Der Mock ist als vi.fn(() => true) typisiert, braucht hier aber das Recht als Argument
	reactiveAuthMock.hasPermission = vi.fn((perm: string) => {
		if (perm === 'vereinsverwaltung.delete_vereinsmitglied') return !!opts.delete;
		return true;
	}) as unknown as typeof reactiveAuthMock.hasPermission;
}

describe('Mitglied-Detailseite — vollständig anonymisieren (Issue #94)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		reactiveAuthMock.initialized = true;
		reactiveAuthMock.accessToken = 'token';
		setUser({ staff: true });
		mocked(vereineApi.listVereine).mockResolvedValue([VEREIN]);
		mocked(vereineApi.getMitglied).mockResolvedValue(NORMAL);
	});

	async function renderSeite() {
		render(MitgliedPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		await screen.findByLabelText(/Vorname/);
	}

	it('normales Mitglied: kein Button, kein Hinweis, Formular bearbeitbar, Bio/Foto sichtbar', async () => {
		await renderSeite();
		expect(screen.queryByRole('button', { name: /Vollständig anonymisieren/ })).toBeNull();
		expect(screen.queryByText(/gemäß DSGVO gelöscht/)).toBeNull();
		expect(screen.getByLabelText(/Vorname/)).toBeEnabled();
		expect(screen.getByText('Profilfoto')).toBeInTheDocument();
	});

	it('nach Schritt 1 (Staff): Warnhinweis, roter Button, Felder gesperrt, Bio/Foto ausgeblendet', async () => {
		mocked(vereineApi.getMitglied).mockResolvedValue(SCHRITT1);
		await renderSeite();
		expect(await screen.findByText(/gemäß DSGVO gelöscht/)).toBeInTheDocument();
		const button = screen.getByRole('button', { name: /Vollständig anonymisieren/ });
		expect(button).toHaveClass('btn-danger');
		expect(screen.getByLabelText(/Vorname/)).toBeDisabled();
		expect(screen.getByLabelText(/Geburtsjahr/)).toBeDisabled();
		expect(screen.queryByText('Profilfoto')).toBeNull();
		expect(screen.getByRole('button', { name: /Speichern/ })).toBeDisabled();
	});

	it('nach Schritt 1 mit delete_vereinsmitglied (kein Staff): Button sichtbar', async () => {
		setUser({ staff: false, delete: true });
		mocked(vereineApi.getMitglied).mockResolvedValue(SCHRITT1);
		await renderSeite();
		expect(
			await screen.findByRole('button', { name: /Vollständig anonymisieren/ })
		).toBeInTheDocument();
	});

	it('nach Schritt 1 ohne Recht zum Löschen: Hinweis, aber kein Button', async () => {
		setUser({ staff: false, delete: false });
		mocked(vereineApi.getMitglied).mockResolvedValue(SCHRITT1);
		await renderSeite();
		expect(await screen.findByText(/gemäß DSGVO gelöscht/)).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: /Vollständig anonymisieren/ })).toBeNull();
	});

	it('nach Schritt 2: Hinweis „vollständig anonymisiert“, kein Button mehr', async () => {
		mocked(vereineApi.getMitglied).mockResolvedValue(SCHRITT2);
		await renderSeite();
		expect(await screen.findByText(/vollständig anonymisiert \(Name/)).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: /Vollständig anonymisieren/ })).toBeNull();
		expect(screen.getByLabelText(/Vorname/)).toBeDisabled();
	});

	async function modalOeffnen() {
		mocked(vereineApi.getMitglied).mockResolvedValue(SCHRITT1);
		await renderSeite();
		await fireEvent.click(await screen.findByRole('button', { name: /Vollständig anonymisieren/ }));
		return await screen.findByText(/unwiderruflich/);
	}

	it('Button öffnet Bestätigung mit Warnung und Namen, ohne API-Call', async () => {
		const msg = await modalOeffnen();
		expect(msg.textContent).toContain('Hans Muster');
		expect(msg.textContent).toContain('Anonym [DSGVO-gelöscht]');
		expect(msg.textContent).toContain('nicht rückgängig');
		expect(vereineApi.anonymisiereMitglied).not.toHaveBeenCalled();
	});

	it('Abbrechen schließt ohne API-Call', async () => {
		await modalOeffnen();
		await fireEvent.click(screen.getByRole('button', { name: /Abbrechen/ }));
		expect(vereineApi.anonymisiereMitglied).not.toHaveBeenCalled();
		expect(toasts.success).not.toHaveBeenCalled();
	});

	it('Bestätigen ruft POST auf, zeigt Erfolg und lädt den anonymisierten Stand neu', async () => {
		await modalOeffnen();
		mocked(vereineApi.anonymisiereMitglied).mockResolvedValue(SCHRITT2);
		mocked(vereineApi.getMitglied).mockResolvedValue(SCHRITT2);
		await fireEvent.click(screen.getByRole('button', { name: /Endgültig anonymisieren/ }));

		await waitFor(() => expect(vereineApi.anonymisiereMitglied).toHaveBeenCalledWith('token', 7));
		await waitFor(() => expect(toasts.success).toHaveBeenCalled());
		expect(await screen.findByText(/vollständig anonymisiert \(Name/)).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: /Vollständig anonymisieren/ })).toBeNull();
	});

	it.each([403, 409])(
		'Fehler %i: Meldung vom Backend als Toast, kein Erfolgs-Toast',
		async (status) => {
			await modalOeffnen();
			const fehler = new APIError(status, { detail: 'Backend-Meldung' });
			mocked(vereineApi.anonymisiereMitglied).mockRejectedValue(fehler);
			await fireEvent.click(screen.getByRole('button', { name: /Endgültig anonymisieren/ }));

			await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(fehler));
			expect(toasts.success).not.toHaveBeenCalled();
			// Zustand bleibt „nach Schritt 1“: Button weiterhin vorhanden
			expect(
				await screen.findByRole('button', { name: /Vollständig anonymisieren/ })
			).toBeInTheDocument();
		}
	);
});
