import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import VeranstaltungPage from '../../routes/verwaltung/veranstaltungen/[id]/+page.svelte';
import type { Veranstaltung, Liga, Mannschaft } from '$lib/api/wettkampf';
import type { Verein } from '$lib/api/vereinsverwaltung';
import type { DruckVorlage } from '$lib/api/druckvorlagen';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { is_staff: true, username: 'staff', email: 'a@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn((_perm: string) => true),
	hasGroup: vi.fn(() => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn(), warning: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/'),
		params: { id: '1' },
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
		listMannschaften: vi.fn()
	}
}));
vi.mock('$lib/api/vereinsverwaltung', () => ({
	vereineApi: { listVereine: vi.fn() }
}));
vi.mock('$lib/api/druckvorlagen', () => ({
	druckvorlagenApi: { list: vi.fn() }
}));
vi.mock('$lib/pdf/print', () => ({
	fetchDruckdaten: vi.fn(),
	generatePdfBytes: vi.fn(),
	downloadPdfBytes: vi.fn()
}));

import { wettkampfApi } from '$lib/api/wettkampf';
import { vereineApi } from '$lib/api/vereinsverwaltung';
import { druckvorlagenApi } from '$lib/api/druckvorlagen';
import { fetchDruckdaten, generatePdfBytes } from '$lib/pdf/print';

const liga: Liga = {
	id: 1,
	name: 'Testliga',
	region_id: 1,
	region_name: 'Testregion',
	disziplin_id: 1,
	disziplin_name: 'Recurve',
	uebergeordnete_liga_id: null,
	uebergeordnete_liga_name: null,
	verantwortlicher_id: 1,
	verantwortlicher_email: 'liga@example.com',
	co_verantwortliche: [],
	beschreibung: '',
	logo_url: null,
	dateien: [],
	total_matches: 0,
	scored_matches: 0,
	modus: 1,
	hat_veranstaltungen: true
};

const verein: Verein = {
	id: 1,
	name: 'SV Adler',
	identifier: 'sva',
	region_id: 1,
	region_name: 'Testregion',
	region_kuerzel_volles: 'TR',
	website: '',
	description: '',
	email: '',
	gegruendet: null,
	logo_url: null
};

const veranstaltung: Veranstaltung = {
	id: 1,
	name: 'Testveranstaltung',
	sportjahr: 2026,
	liga_id: 1,
	liga_name: 'Testliga',
	ligaleiter: [{ id: 1, email: 'liga@example.com' }],
	meldedeadline: '2026-01-01',
	groesse: 4,
	phase: 2,
	has_custom_spielplan: false,
	standard_vorlagen: []
};

const mannschaft: Mannschaft = {
	id: 1,
	verein_id: 1,
	verein_name: 'SV Adler',
	sportjahr: 2026,
	nummer: 1,
	veranstaltung_id: 1,
	veranstaltung_name: 'Testveranstaltung',
	veranstaltung_phase: 2,
	liga_id: 1,
	liga_name: 'Testliga',
	mitglieder_count: 3,
	nummer_fixiert: false,
	nummer_doppelt: false,
	startposition: 1,
	beschreibung: '',
	foto_url: null
};

const standardVorlage: DruckVorlage = {
	id: 1,
	name: 'Standard',
	dokument_typ: 'mannschaftsschild',
	sichtbarkeit: 'oeffentlich',
	owner_id: 1,
	template_json: { basePdf: { width: 297, height: 210 }, schemas: [[]] },
	ist_standard: true,
	erstellt_am: '2026-01-01T00:00:00Z',
	aktualisiert_am: '2026-01-01T00:00:00Z'
};

describe('Veranstaltungs-Detailseite — Mannschaftsschilder-Druck-Button', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.hasPermission.mockReturnValue(true);
		mockAuth.user.is_staff = true;
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([liga]);
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([verein]);
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(veranstaltung);
		(wettkampfApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getSpielplanTemplate as ReturnType<typeof vi.fn>).mockResolvedValue({
			rows: [],
			is_custom: false
		});
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([mannschaft]);
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([standardVorlage]);
		(fetchDruckdaten as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ mannschaft_bezeichnung: 'SV Adler', veranstaltung_name: 'Testveranstaltung' }
		]);
		(generatePdfBytes as ReturnType<typeof vi.fn>).mockResolvedValue(new Uint8Array([1, 2, 3]));
		global.URL.createObjectURL = vi.fn(() => '');
		global.URL.revokeObjectURL = vi.fn();
	});

	it('opens the PDF-Vorschau for Mannschaftsschilder (veranstaltung-scoped) for Admin', async () => {
		const user = userEvent.setup();
		render(VeranstaltungPage);
		await waitFor(() =>
			expect(screen.getByRole('button', { name: /Mannschaftsschilder/ })).toBeInTheDocument()
		);

		await user.click(screen.getByRole('button', { name: /Mannschaftsschilder/ }));

		await waitFor(() =>
			expect(druckvorlagenApi.list).toHaveBeenCalledWith('token', 'mannschaftsschild', {
				type: 'veranstaltung',
				id: 1
			})
		);
		expect(fetchDruckdaten).toHaveBeenCalledWith(
			'mannschaftsschild',
			{ type: 'veranstaltung', id: 1 },
			'token'
		);
	});

	it('hides the Mannschaftsschilder-Button for Sportleiter/Ausrichter (kein change_liga)', async () => {
		mockAuth.user.is_staff = false;
		mockAuth.hasPermission.mockImplementation((perm: string) => perm !== 'wettkampf.change_liga');
		render(VeranstaltungPage);
		await waitFor(() => expect(wettkampfApi.getVeranstaltung).toHaveBeenCalled());

		expect(screen.queryByRole('button', { name: /Mannschaftsschilder/ })).not.toBeInTheDocument();
	});
});
