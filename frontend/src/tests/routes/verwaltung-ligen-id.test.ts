import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import LigaFormPage from '../../routes/verwaltung/ligen/[id]/+page.svelte';
import { reactiveAuthMock } from '../mocks/authReactive.svelte';

// Tests für Issue #9: Co-Ligaleiter-Multi-Select im Liga-Formular.

vi.mock('$lib/stores/auth.svelte', async () => {
	const { reactiveAuthMock } = await import('../mocks/authReactive.svelte');
	return { auth: reactiveAuthMock };
});
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));

let currentLigaId = '5';
vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/'),
		get params() {
			return { id: currentLigaId };
		},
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

vi.mock('$lib/api/wettkampf', () => ({
	wettkampfApi: {
		getLiga: vi.fn(),
		listDisziplinen: vi.fn(),
		listLigen: vi.fn(),
		createLiga: vi.fn(),
		updateLiga: vi.fn(),
		uploadLigaDatei: vi.fn(),
		deleteLigaDatei: vi.fn(),
		uploadLigaLogo: vi.fn(),
		deleteLigaLogo: vi.fn()
	}
}));
vi.mock('$lib/api/vereinsverwaltung', () => ({
	vereineApi: { listRegionen: vi.fn() }
}));
vi.mock('$lib/api/admin', () => ({
	adminApi: { listUsersByGroup: vi.fn() }
}));

import { wettkampfApi } from '$lib/api/wettkampf';
import { vereineApi } from '$lib/api/vereinsverwaltung';
import { adminApi } from '$lib/api/admin';

const REGION = { id: 1, region_name: 'Testregion' };
const DISZIPLIN = { id: 1, name: 'Recurve' };
const PRIMAER = { id: 1, username: 'primaer', email: 'primaer@test.de' };
const CO = { id: 2, username: 'co', email: 'co@test.de' };
const KANDIDAT = { id: 3, username: 'kandidat', email: 'kandidat@test.de' };

function makeLiga(overrides: Partial<Record<string, unknown>> = {}) {
	return {
		id: 5,
		name: 'Testliga',
		region_id: 1,
		region_name: 'Testregion',
		disziplin_id: 1,
		disziplin_name: 'Recurve',
		uebergeordnete_liga_id: null,
		uebergeordnete_liga_name: null,
		verantwortlicher_id: 1,
		verantwortlicher_email: 'primaer@test.de',
		co_verantwortliche: [{ id: 2, email: 'co@test.de' }],
		beschreibung: '',
		logo_url: null,
		dateien: [],
		total_matches: 0,
		scored_matches: 0,
		modus: 1,
		hat_veranstaltungen: false,
		...overrides
	};
}

describe('Liga-Formular — Co-Ligaleiter (Issue #9)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		currentLigaId = '5';
		reactiveAuthMock.initialized = true;
		reactiveAuthMock.accessToken = 'token';
		reactiveAuthMock.hasPermission = vi.fn(() => true);
		(vereineApi.listRegionen as ReturnType<typeof vi.fn>).mockResolvedValue([REGION]);
		(wettkampfApi.listDisziplinen as ReturnType<typeof vi.fn>).mockResolvedValue([DISZIPLIN]);
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([]);
	});

	it('Staff: Feld ist vorbelegt mit bestehenden Co-Ligaleitern und Speichern sendet co_verantwortliche_ids', async () => {
		reactiveAuthMock.user = {
			id: 1,
			is_staff: true,
			username: 'staff',
			email: 'staff@test.de',
			groups: [],
			permissions: []
		};
		(adminApi.listUsersByGroup as ReturnType<typeof vi.fn>).mockImplementation((_token, group) =>
			Promise.resolve(group === 'Ligaleiter' ? [PRIMAER, CO, KANDIDAT] : [])
		);
		(wettkampfApi.getLiga as ReturnType<typeof vi.fn>).mockResolvedValue(makeLiga());
		(wettkampfApi.updateLiga as ReturnType<typeof vi.fn>).mockResolvedValue(makeLiga());

		render(LigaFormPage);

		await waitFor(() => expect(wettkampfApi.getLiga).toHaveBeenCalled());
		// bestehender Co-Ligaleiter erscheint als entfernbare Badge …
		const removeButton = await screen.findByRole('button', { name: 'Entfernen' });
		expect(removeButton.closest('span')?.textContent).toContain('co (co@test.de)');
		// … und steht deshalb nicht mehr in der Dropdown-Optionsliste (schon zugeordnet)
		const select = screen.getByLabelText('Co-Ligaleiter') as HTMLSelectElement;
		expect(Array.from(select.options).some((o) => o.value === String(CO.id))).toBe(false);
		expect(Array.from(select.options).some((o) => o.value === String(KANDIDAT.id))).toBe(true);

		await fireEvent.change(select, { target: { value: String(KANDIDAT.id) } });
		await waitFor(() =>
			expect(screen.getAllByRole('button', { name: 'Entfernen' })).toHaveLength(2)
		);

		await fireEvent.submit(screen.getByRole('button', { name: /speichern/i }).closest('form')!);

		await waitFor(() => expect(wettkampfApi.updateLiga).toHaveBeenCalled());
		const [, , payload] = (wettkampfApi.updateLiga as ReturnType<typeof vi.fn>).mock.calls[0];
		expect(payload.co_verantwortliche_ids).toEqual(expect.arrayContaining([2, 3]));
	});

	it('Nicht-Staff ohne Zuständigkeit: Feld wird read-only mit Hinweistext angezeigt', async () => {
		reactiveAuthMock.user = {
			id: 99,
			is_staff: false,
			username: 'fremder',
			email: 'fremder@test.de',
			groups: [],
			permissions: []
		};
		(adminApi.listUsersByGroup as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getLiga as ReturnType<typeof vi.fn>).mockResolvedValue(makeLiga());

		render(LigaFormPage);

		await waitFor(() => expect(wettkampfApi.getLiga).toHaveBeenCalled());
		await waitFor(() => expect(screen.getByText('co@test.de')).toBeInTheDocument());
		expect(screen.queryByLabelText('co (co@test.de)')).not.toBeInTheDocument();
		expect(
			screen.getByText('Nur Admins können Co-Ligaleiter über dieses Formular verwalten.')
		).toBeInTheDocument();
	});

	it('Neuanlage: Co-Ligaleiter-Feld wird nicht angezeigt', async () => {
		currentLigaId = 'neu';
		reactiveAuthMock.user = {
			id: 1,
			is_staff: true,
			username: 'staff',
			email: 'staff@test.de',
			groups: [],
			permissions: []
		};
		(adminApi.listUsersByGroup as ReturnType<typeof vi.fn>).mockResolvedValue([]);

		render(LigaFormPage);

		await waitFor(() => expect(vereineApi.listRegionen).toHaveBeenCalled());
		expect(screen.queryByText('Co-Ligaleiter')).not.toBeInTheDocument();
	});
});
