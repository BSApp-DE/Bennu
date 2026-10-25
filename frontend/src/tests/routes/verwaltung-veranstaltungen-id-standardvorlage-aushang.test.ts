import { render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import VeranstaltungFormPage from '../../routes/verwaltung/veranstaltungen/[id]/+page.svelte';

// Tests für Issue #126: Dokumenttyp „Aushang“ in den veranstaltungsbezogenen Standardvorlagen.
//

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: {
		id: 1,
		is_staff: true,
		username: 'staff',
		email: 'staff@test.de',
		groups: [],
		permissions: []
	},
	hasPermission: vi.fn(() => true),
	hasGroup: vi.fn(() => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/'),
		params: { id: '10' },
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
		listLigen: vi.fn(),
		getVeranstaltung: vi.fn(),
		listWettkampftage: vi.fn(),
		getSpielplanTemplate: vi.fn(),
		listMannschaften: vi.fn(),
		createVeranstaltung: vi.fn(),
		updateVeranstaltung: vi.fn(),
		createWettkampftag: vi.fn(),
		updateWettkampftag: vi.fn()
	}
}));
vi.mock('$lib/api/vereinsverwaltung', () => ({
	vereineApi: { listVereine: vi.fn() }
}));
vi.mock('$lib/api/druckvorlagen', () => ({
	druckvorlagenApi: { list: vi.fn() }
}));

import { wettkampfApi } from '$lib/api/wettkampf';
import { vereineApi } from '$lib/api/vereinsverwaltung';
import { druckvorlagenApi } from '$lib/api/druckvorlagen';

function makeVeranstaltung() {
	return {
		id: 10,
		name: 'Testveranstaltung',
		sportjahr: 2026,
		liga_id: 1,
		liga_name: 'Testliga',
		ligaleiter: [{ id: 1, email: 'primaer@test.de' }],
		meldedeadline: '2026-06-01',
		groesse: 4,
		phase: 1,
		has_custom_spielplan: false,
		standard_vorlagen: []
	};
}

describe('Veranstaltungs-Formular — Standardvorlage Aushang (Issue #126)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.user = { ...mockAuth.user, is_staff: true };
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 1, name: 'Testliga' }
		]);
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getSpielplanTemplate as ReturnType<typeof vi.fn>).mockResolvedValue(null);
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 77, name: 'Mein Aushang', dokument_typ: 'aushang' }
		]);
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);
	});

	it('listet „Aushang“ unter Standardvorlagen und lädt dafür die Vorlagen', async () => {
		render(VeranstaltungFormPage);
		await waitFor(() => expect(druckvorlagenApi.list).toHaveBeenCalledWith('token', 'aushang'));

		const select = await screen.findByLabelText('Aushang');
		expect(select).toBeInTheDocument();
		expect(select.id).toBe('standardvorlage-aushang');
		expect(within(select).getByRole('option', { name: 'Mein Aushang' })).toBeInTheDocument();
	});
});
