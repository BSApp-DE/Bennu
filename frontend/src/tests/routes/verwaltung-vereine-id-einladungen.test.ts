import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import VereinFormPage from '../../routes/verwaltung/vereine/[id]/+page.svelte';
import { reactiveAuthMock } from '../mocks/authReactive.svelte';

// Tests für Issue #52: offene Einladungen anzeigen/widerrufen + E-Mail-Client-Validierung.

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

function makeEinladung(overrides: Partial<Record<string, unknown>> = {}) {
	return {
		id: 1,
		email: 'offen@example.de',
		rolle: 'Sportleiter',
		erstellt_am: '2026-09-01T10:00:00Z',
		...overrides
	};
}

describe('Vereinsdetail — offene Einladungen (Issue #52)', () => {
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
		(vereineApi.listVereinBenutzer as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([]);
	});

	it('zeigt offene Einladungen an', async () => {
		(vereineApi.listVereinEinladungen as ReturnType<typeof vi.fn>).mockResolvedValue([
			makeEinladung()
		]);

		render(VereinFormPage);

		await waitFor(() => expect(vereineApi.listVereinEinladungen).toHaveBeenCalledWith('token', 5));
		expect(await screen.findByText('offen@example.de')).toBeInTheDocument();
		expect(screen.getAllByText('Sportleiter').length).toBeGreaterThan(0);
	});

	it('zeigt Leerzustand ohne offene Einladungen', async () => {
		(vereineApi.listVereinEinladungen as ReturnType<typeof vi.fn>).mockResolvedValue([]);

		render(VereinFormPage);

		await waitFor(() => expect(vereineApi.listVereinEinladungen).toHaveBeenCalled());
		expect(await screen.findByText('Keine offenen Einladungen.')).toBeInTheDocument();
	});

	it('Widerrufen entfernt Eintrag aus der Liste', async () => {
		(vereineApi.listVereinEinladungen as ReturnType<typeof vi.fn>).mockResolvedValue([
			makeEinladung()
		]);
		(vereineApi.widerrufeEinladung as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);

		render(VereinFormPage);

		const button = await screen.findByTitle('Einladung widerrufen');
		await fireEvent.click(button);

		await waitFor(() =>
			expect(vereineApi.widerrufeEinladung).toHaveBeenCalledWith('token', 5, 1)
		);
		await waitFor(() => expect(screen.queryByText('offen@example.de')).not.toBeInTheDocument());
	});

	it('ungültiges E-Mail-Format: Fehler-Feedback + Senden-Button disabled', async () => {
		// Hinweis: type="email" saniert führende/nachfolgende Leerzeichen bereits nativ
		// im Browser (WHATWG value sanitization algorithm) — sowas lässt sich per DOM
		// nicht simulieren. Interne Leerzeichen bleiben aber erhalten und decken die
		// Format-Validierung ab.
		(vereineApi.listVereinEinladungen as ReturnType<typeof vi.fn>).mockResolvedValue([]);

		const { container } = render(VereinFormPage);
		await waitFor(() => expect(vereineApi.listVereinEinladungen).toHaveBeenCalled());

		const input = await screen.findByPlaceholderText('benutzer@example.de');
		await fireEvent.input(input, { target: { value: 'ungueltige eingabe' } });

		await waitFor(() => expect(container.querySelector('.invalid-feedback')).not.toBeNull());
		expect(container.querySelector('.invalid-feedback')?.textContent?.trim()).toBe(
			'Bitte eine gültige E-Mail-Adresse ohne Leerzeichen am Anfang oder Ende eingeben.'
		);
		const sendButton = screen.getByRole('button', { name: /Einladung senden/i });
		expect(sendButton).toBeDisabled();
	});

	it('gültige E-Mail aktiviert den Senden-Button', async () => {
		(vereineApi.listVereinEinladungen as ReturnType<typeof vi.fn>).mockResolvedValue([]);

		render(VereinFormPage);
		await waitFor(() => expect(vereineApi.listVereinEinladungen).toHaveBeenCalled());

		const input = screen.getByPlaceholderText('benutzer@example.de');
		await fireEvent.input(input, { target: { value: 'gueltig@example.de' } });

		const sendButton = screen.getByRole('button', { name: /Einladung senden/i });
		expect(sendButton).not.toBeDisabled();
	});
});
