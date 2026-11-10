import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import LigaFormPage from '../../routes/verwaltung/ligen/[id]/+page.svelte';
import { reactiveAuthMock } from '../mocks/authReactive.svelte';

// Tests für Bug #133: Ligaleiter müssen eine übergeordnete Liga angeben.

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

describe('Liga-Formular — Pflicht Übergeordnete Liga (Bug #133)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		currentLigaId = 'neu';
		reactiveAuthMock.initialized = true;
		reactiveAuthMock.accessToken = 'token';
		reactiveAuthMock.hasPermission = vi.fn(() => true);
		(vereineApi.listRegionen as ReturnType<typeof vi.fn>).mockResolvedValue([REGION]);
		(wettkampfApi.listDisziplinen as ReturnType<typeof vi.fn>).mockResolvedValue([DISZIPLIN]);
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			makeLiga({ id: 7, name: 'Eigene Liga' })
		]);
		(adminApi.listUsersByGroup as ReturnType<typeof vi.fn>).mockResolvedValue([]);
	});

	function setUser(isStaff: boolean) {
		reactiveAuthMock.user = {
			id: 1,
			is_staff: isStaff,
			username: 'u',
			email: 'u@test.de',
			groups: [],
			permissions: []
		};
	}

	it('Ligaleiter: keine Option „keine“, Feld ist Pflicht', async () => {
		setUser(false);
		render(LigaFormPage);
		const select = (await screen.findByLabelText('Übergeordnete Liga')) as HTMLSelectElement;
		await waitFor(() => expect(select.required).toBe(true));
		const labels = Array.from(select.options).map((o) => o.textContent?.trim());
		expect(labels).not.toContain('— keine —');
		expect(labels).toContain('Eigene Liga');
	});

	it('Admin: Option „keine“ bleibt verfügbar', async () => {
		setUser(true);
		render(LigaFormPage);
		const select = (await screen.findByLabelText('Übergeordnete Liga')) as HTMLSelectElement;
		await waitFor(() => expect(select.required).toBe(false));
		expect(Array.from(select.options).map((o) => o.textContent?.trim())).toContain('— keine —');
	});
});
