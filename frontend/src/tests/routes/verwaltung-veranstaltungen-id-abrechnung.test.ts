import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import VeranstaltungFormPage from '../../routes/verwaltung/veranstaltungen/[id]/+page.svelte';

// Tests für Issue #14: Startgeld-Feld + Abrechnung-Druck-Button auf der
// Veranstaltungs-Detailseite (nur Ligaleiter eigene Liga + Admin).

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
		sportjahr: 2026,
		liga_id: 1,
		liga_name: 'Testliga',
		ligaleiter: [{ id: 1, email: 'primaer@test.de' }],
		meldedeadline: '2026-06-01',
		groesse: 4,
		phase: 1,
		has_custom_spielplan: false,
		startgeld: '50.00',
		standard_vorlagen: [],
		...overrides
	};
}

describe('Veranstaltungs-Formular — Startgeld + Abrechnung (Issue #14)', () => {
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
		(fetchDruckdaten as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ veranstaltung_name: 'Testveranstaltung', tabelle: '[]', gesamtsumme: '0.00 €' }
		]);
		global.URL.createObjectURL = vi.fn(() => '');
		global.URL.revokeObjectURL = vi.fn();
	});

	it('zeigt das gespeicherte Startgeld im Formular an', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);

		render(VeranstaltungFormPage);

		await waitFor(() => expect(wettkampfApi.getVeranstaltung).toHaveBeenCalled());
		const startgeldInput = await screen.findByLabelText('Startgeld pro Wettkampftag (€)');
		expect(startgeldInput).toHaveValue(50);
	});

	it('schickt das geänderte Startgeld beim Speichern mit', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);
		(wettkampfApi.updateVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);

		render(VeranstaltungFormPage);

		const startgeldInput = await screen.findByLabelText('Startgeld pro Wettkampftag (€)');
		await fireEvent.input(startgeldInput, { target: { value: '75' } });

		const form = startgeldInput.closest('form')!;
		await fireEvent.submit(form);

		await waitFor(() => expect(wettkampfApi.updateVeranstaltung).toHaveBeenCalled());
		const [, , payload] = (wettkampfApi.updateVeranstaltung as ReturnType<typeof vi.fn>).mock
			.calls[0];
		expect(payload).toMatchObject({ startgeld: 75 });
	});

	it('öffnet die PDF-Vorschau der Abrechnung für Ligaleiter/Admin', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);
		const user = userEvent.setup();

		render(VeranstaltungFormPage);

		await user.click(await screen.findByRole('button', { name: /Abrechnung drucken/ }));

		await waitFor(() =>
			expect(druckvorlagenApi.list).toHaveBeenCalledWith('token', 'abrechnung', {
				type: 'veranstaltung',
				id: 10
			})
		);
		expect(fetchDruckdaten).toHaveBeenCalledWith(
			'abrechnung',
			{ type: 'veranstaltung', id: 10 },
			'token'
		);
	});

	it('versteckt den Abrechnung-Button für Sportleiter (kein change_liga)', async () => {
		mockAuth.user.is_staff = false;
		mockAuth.hasPermission.mockImplementation(
			(perm: string) => perm === 'wettkampf.change_veranstaltung'
		);
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);

		render(VeranstaltungFormPage);

		await waitFor(() => expect(wettkampfApi.getVeranstaltung).toHaveBeenCalled());
		expect(
			screen.queryByRole('button', { name: /Abrechnung drucken/ })
		).not.toBeInTheDocument();
	});
});
