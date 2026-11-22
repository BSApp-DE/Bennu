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
		getWettkampftagVerbindungen: vi.fn(),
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
	event_id: 1,
	event_name: 'Testliga',
	event_phase: 2,
	day_number: 1,
	date: '2026-06-15',
	street: '',
	postal_code: '',
	location_name: '',
	location_info: '',
	start_time: '10:00',
	host_id: null,
	host_name: null,
	total_matches: 0,
	scored_matches: 0,
	league_mode: 1
};

const veranstaltung: Veranstaltung = {
	id: 1,
	name: 'Testliga',
	sport_year: 2026,
	league_id: 1,
	league_name: 'Testliga',
	league_managers: [{ id: 1, email: 'liga@example.com' }],
	registration_deadline: '2026-01-01',
	size: 4,
	phase: 2,
	has_custom_schedule: false
};

const standardVorlage: DruckVorlage = {
	id: 1,
	name: 'Standard',
	document_type: 'lizenzen',
	visibility: 'oeffentlich',
	owner_id: 1,
	template_json: { basePdf: 'x', schemas: [[]] },
	is_default: true,
	created_at: '2026-01-01T00:00:00Z',
	updated_at: '2026-01-01T00:00:00Z'
};

describe('Durchführung Wettkampftag-Detail — Druckdaten-Buttons', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.hasPermission.mockReturnValue(true);
		mockAuth.user.is_staff = true;
		(wettkampfApi.getWettkampftag as ReturnType<typeof vi.fn>).mockResolvedValue(wettkampftag);
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(veranstaltung);
		(wettkampfApi.getTabelle as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getSpielplan as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getWettkampftagVerbindungen as ReturnType<typeof vi.fn>).mockRejectedValue(
			new Error('not found')
		);
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([standardVorlage]);
		(fetchDruckdaten as ReturnType<typeof vi.fn>).mockResolvedValue([{ nachname: 'Test' }]);
		(generatePdfBytes as ReturnType<typeof vi.fn>).mockResolvedValue(new Uint8Array([1, 2, 3]));
		global.URL.createObjectURL = vi.fn(() => '');
		global.URL.revokeObjectURL = vi.fn();
	});

	it('opens the PDF-Vorschau for Lizenzen (wettkampftag-scoped)', async () => {
		const user = userEvent.setup();
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.click(screen.getByRole('button', { name: /Lizenzen/ }));

		await waitFor(() =>
			expect(druckvorlagenApi.list).toHaveBeenCalledWith('token', 'lizenzen', {
				type: 'wettkampftag',
				id: 1
			})
		);
		expect(fetchDruckdaten).toHaveBeenCalledWith(
			'lizenzen',
			{ type: 'wettkampftag', id: 1 },
			'token'
		);
	});

	it('opens the PDF-Vorschau for Rückennummern (wettkampftag-scoped)', async () => {
		const user = userEvent.setup();
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.click(screen.getByRole('button', { name: /Rückennummern/ }));

		await waitFor(() =>
			expect(druckvorlagenApi.list).toHaveBeenCalledWith('token', 'rueckennummern', {
				type: 'wettkampftag',
				id: 1
			})
		);
		expect(fetchDruckdaten).toHaveBeenCalledWith(
			'rueckennummern',
			{ type: 'wettkampftag', id: 1 },
			'token'
		);
	});

	it('opens the PDF-Vorschau for Urkunden (wettkampftag-scoped)', async () => {
		const user = userEvent.setup();
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.click(screen.getByRole('button', { name: /Urkunden/ }));

		await waitFor(() =>
			expect(druckvorlagenApi.list).toHaveBeenCalledWith('token', 'urkunde', {
				type: 'wettkampftag',
				id: 1
			})
		);
		expect(fetchDruckdaten).toHaveBeenCalledWith(
			'urkunde',
			{ type: 'wettkampftag', id: 1 },
			'token'
		);
	});

	it('hides the Urkunden-Button for users without view_druckvorlage permission (Sportleiter)', async () => {
		mockAuth.user.is_staff = false;
		mockAuth.hasPermission.mockImplementation(
			(perm: string) => perm !== 'wettkampf.view_druckvorlage'
		);
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(screen.queryByRole('button', { name: /Urkunden/ })).not.toBeInTheDocument();
	});
});
