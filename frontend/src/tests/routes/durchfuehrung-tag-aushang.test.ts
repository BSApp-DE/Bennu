import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import DurchfuehrungTagPage from '../../routes/durchfuehrung/[tag_id]/+page.svelte';
import type { Veranstaltung, Wettkampftag } from '$lib/api/wettkampf';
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
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/'),
		params: { tag_id: '1' },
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
		getWettkampftag: vi.fn(),
		getSpielplan: vi.fn(),
		getVeranstaltung: vi.fn(),
		getTabelle: vi.fn(),
		listWettkampftage: vi.fn(),
		getWettkampftagToken: vi.fn(),
		advanceBracket: vi.fn(),
		createSpielplan: vi.fn(),
		deleteSpielplan: vi.fn(),
		setStartaufstellung: vi.fn()
	}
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
import { druckvorlagenApi } from '$lib/api/druckvorlagen';
import { fetchDruckdaten, generatePdfBytes } from '$lib/pdf/print';

const wettkampftag: Wettkampftag = {
	id: 1,
	veranstaltung_id: 1,
	veranstaltung_name: 'Testliga',
	veranstaltung_phase: 2,
	tag: 1,
	datum: '2026-06-15',
	strasse: '',
	plz: '',
	ortsname: '',
	ortsinfo: '',
	beginn: '10:00',
	ausrichter_id: null,
	ausrichter_name: null,
	total_matches: 0,
	scored_matches: 0,
	liga_modus: 1
};

const veranstaltung: Veranstaltung = {
	id: 1,
	name: 'Testliga',
	sportjahr: 2026,
	liga_id: 1,
	liga_name: 'Testliga',
	ligaleiter: [{ id: 1, email: 'liga@example.com' }],
	meldedeadline: '2026-01-01',
	groesse: 4,
	phase: 2,
	has_custom_spielplan: false
};

const standardVorlage: DruckVorlage = {
	id: 1,
	name: 'Standard',
	dokument_typ: 'aushang',
	sichtbarkeit: 'oeffentlich',
	owner_id: 1,
	template_json: { basePdf: { width: 210, height: 297 }, schemas: [[]] },
	ist_standard: true,
	erstellt_am: '2026-01-01T00:00:00Z',
	aktualisiert_am: '2026-01-01T00:00:00Z'
};

describe('Durchführung Wettkampftag-Detail — Aushang-Button (Issue #126)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.hasPermission.mockReturnValue(true);
		mockAuth.user.is_staff = true;
		(wettkampfApi.getWettkampftag as ReturnType<typeof vi.fn>).mockResolvedValue(wettkampftag);
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(veranstaltung);
		(wettkampfApi.getTabelle as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getSpielplan as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getWettkampftagToken as ReturnType<typeof vi.fn>).mockRejectedValue(
			new Error('not found')
		);
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([standardVorlage]);
		(fetchDruckdaten as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ liga_name: 'Testliga', qr_url: 'http://localhost/ligen/1?tab=tabelle' }
		]);
		(generatePdfBytes as ReturnType<typeof vi.fn>).mockResolvedValue(new Uint8Array([1, 2, 3]));
		global.URL.createObjectURL = vi.fn(() => '');
		global.URL.revokeObjectURL = vi.fn();
	});

	it('opens the PDF-Vorschau for Aushang (wettkampftag-scoped) for Admin', async () => {
		const user = userEvent.setup();
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.click(screen.getByRole('button', { name: /Aushang/ }));

		await waitFor(() =>
			expect(druckvorlagenApi.list).toHaveBeenCalledWith('token', 'aushang', {
				type: 'wettkampftag',
				id: 1
			})
		);
		expect(fetchDruckdaten).toHaveBeenCalledWith(
			'aushang',
			{ type: 'wettkampftag', id: 1 },
			'token'
		);
	});

	it('shows the Aushang-Button for Ausrichter (run_wettkampftag)', async () => {
		mockAuth.user.is_staff = false;
		mockAuth.hasPermission.mockImplementation(
			(perm: string) => perm === 'wettkampf.run_wettkampftag'
		);
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(screen.getByRole('button', { name: /Aushang/ })).toBeInTheDocument();
	});

	it('shows the Aushang-Button for Ligaleiter (change_liga)', async () => {
		mockAuth.user.is_staff = false;
		mockAuth.hasPermission.mockImplementation((perm: string) => perm === 'wettkampf.change_liga');
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(screen.getByRole('button', { name: /Aushang/ })).toBeInTheDocument();
	});

	it('hides the Aushang-Button for Sportleiter (kein change_liga/run_wettkampftag)', async () => {
		mockAuth.user.is_staff = false;
		mockAuth.hasPermission.mockReturnValue(false);
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(screen.queryByRole('button', { name: /Aushang/ })).not.toBeInTheDocument();
	});
});
