import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import VeranstaltungFormPage from '../../routes/verwaltung/veranstaltungen/[id]/+page.svelte';

// Tests für Issue #195: Auf-/Abstiegsplätze je Veranstaltung auf der Detailseite.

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
		updateVeranstaltung: vi.fn()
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
import { fetchDruckdaten } from '$lib/pdf/print';

function makeVeranstaltung(overrides: Partial<Record<string, unknown>> = {}) {
	return {
		id: 10,
		name: 'Testveranstaltung',
		sport_year: 2026,
		league_id: 1,
		league_name: 'Testliga',
		league_managers: [],
		registration_deadline: '2026-06-01',
		size: 8,
		phase: 1,
		has_custom_schedule: false,
		entry_fee: '0.00',
		promotion_places: 1,
		relegation_places: 2,
		default_templates: [],
		...overrides
	};
}

describe('Veranstaltungs-Formular — Auf-/Abstiegsplätze (Issue #195)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 1, name: 'Testliga' }
		]);
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getSpielplanTemplate as ReturnType<typeof vi.fn>).mockResolvedValue(null);
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);
		(wettkampfApi.updateVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);
	});

	it('zeigt die gespeicherten Plätze an', async () => {
		render(VeranstaltungFormPage);
		expect(await screen.findByLabelText('Aufstiegsplätze')).toHaveValue(1);
		expect(screen.getByLabelText('Abstiegsplätze')).toHaveValue(2);
	});

	it('schickt geänderte Plätze beim Speichern mit', async () => {
		render(VeranstaltungFormPage);
		const auf = await screen.findByLabelText('Aufstiegsplätze');
		await fireEvent.input(auf, { target: { value: '2' } });
		await fireEvent.input(screen.getByLabelText('Abstiegsplätze'), { target: { value: '3' } });
		await fireEvent.submit(auf.closest('form')!);

		await waitFor(() => expect(wettkampfApi.updateVeranstaltung).toHaveBeenCalled());
		const [, , payload] = (wettkampfApi.updateVeranstaltung as ReturnType<typeof vi.fn>).mock
			.calls[0];
		expect(payload).toMatchObject({ promotion_places: 2, relegation_places: 3 });
	});

	it('sperrt die Felder bei abgeschlossener Veranstaltung', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung({ phase: 3 })
		);
		render(VeranstaltungFormPage);
		expect(await screen.findByLabelText('Aufstiegsplätze')).toBeDisabled();
		expect(screen.getByLabelText('Abstiegsplätze')).toBeDisabled();
	});
});
