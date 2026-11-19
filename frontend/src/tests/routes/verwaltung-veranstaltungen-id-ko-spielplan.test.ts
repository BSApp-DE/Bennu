import { render, screen, waitFor, fireEvent, within } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import VeranstaltungFormPage from '../../routes/verwaltung/veranstaltungen/[id]/+page.svelte';

// Tests für Issue #67: KO-spezifischer Spielplan-Template-Editor (Baum-Struktur mit
// Scheiben + Runden-Verkettung statt der flachen Satzsystem-Tabelle).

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

const mockToasts = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: mockToasts,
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
		setSpielplanTemplate: vi.fn(),
		resetSpielplanTemplate: vi.fn(),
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

import { wettkampfApi } from '$lib/api/wettkampf';
import { vereineApi } from '$lib/api/vereinsverwaltung';
import { druckvorlagenApi } from '$lib/api/druckvorlagen';

// Baum-Struktur aus backend/wettkampf/api/_constants.py::_KO_SPIELPLAN_4 (4er-KO):
// Runde 1 = Viertelfinale-Äquivalent (2 Begegnungen), Runde 2 = Bronze, Runde 3 = Gold.
const KO_TEMPLATE_ROWS_4 = [
	{
		number: 1,
		pair: 1,
		home: 1,
		away: 4,
		target_home: 3,
		target_away: 4,
		parent_number: 0,
		parent_home: 0,
		parent_away: 0
	},
	{
		number: 1,
		pair: 2,
		home: 2,
		away: 3,
		target_home: 5,
		target_away: 6,
		parent_number: 0,
		parent_home: 0,
		parent_away: 0
	},
	{
		number: 2,
		pair: 1,
		home: 0,
		away: 0,
		target_home: 3,
		target_away: 4,
		parent_number: 1,
		parent_home: 1,
		parent_away: 2
	},
	{
		number: 3,
		pair: 1,
		home: 0,
		away: 0,
		target_home: 3,
		target_away: 4,
		parent_number: 1,
		parent_home: 1,
		parent_away: 2
	}
];

// Baum-Struktur aus backend/wettkampf/api/_constants.py::_KO_SPIELPLAN_8 (8er-KO):
// Runde 1 = Viertelfinale (4 Begegnungen), Runde 2 = Halbfinale (2 Begegnungen),
// Runde 3 = Bronze, Runde 4 = Gold. Bronze UND Gold referenzieren beide Runde 2
// (parent_nr=2) — nicht ihre jeweils unmittelbare Vorgängerrunde.
const KO_TEMPLATE_ROWS_8 = [
	{
		number: 1,
		pair: 1,
		home: 1,
		away: 8,
		target_home: 1,
		target_away: 2,
		parent_number: 0,
		parent_home: 0,
		parent_away: 0
	},
	{
		number: 1,
		pair: 2,
		home: 2,
		away: 7,
		target_home: 3,
		target_away: 4,
		parent_number: 0,
		parent_home: 0,
		parent_away: 0
	},
	{
		number: 1,
		pair: 3,
		home: 3,
		away: 6,
		target_home: 5,
		target_away: 6,
		parent_number: 0,
		parent_home: 0,
		parent_away: 0
	},
	{
		number: 1,
		pair: 4,
		home: 4,
		away: 5,
		target_home: 7,
		target_away: 8,
		parent_number: 0,
		parent_home: 0,
		parent_away: 0
	},
	{
		number: 2,
		pair: 1,
		home: 0,
		away: 0,
		target_home: 3,
		target_away: 4,
		parent_number: 1,
		parent_home: 1,
		parent_away: 2
	},
	{
		number: 2,
		pair: 2,
		home: 0,
		away: 0,
		target_home: 5,
		target_away: 6,
		parent_number: 1,
		parent_home: 3,
		parent_away: 4
	},
	{
		number: 3,
		pair: 1,
		home: 0,
		away: 0,
		target_home: 3,
		target_away: 4,
		parent_number: 2,
		parent_home: 1,
		parent_away: 2
	},
	{
		number: 4,
		pair: 1,
		home: 0,
		away: 0,
		target_home: 3,
		target_away: 4,
		parent_number: 2,
		parent_home: 1,
		parent_away: 2
	}
];

function makeVeranstaltung(overrides: Partial<Record<string, unknown>> = {}) {
	return {
		id: 10,
		name: 'Testveranstaltung',
		sport_year: 2026,
		league_id: 1,
		league_name: 'Test-KO-Liga',
		league_mode: 2, // Liga.Modus.KOSYSTEM
		league_managers: [],
		registration_deadline: '2026-06-01',
		size: 4,
		phase: 1,
		has_custom_schedule: false,
		default_templates: [],
		...overrides
	};
}

async function renderAndExpandEditor() {
	render(VeranstaltungFormPage);
	await waitFor(() => expect(wettkampfApi.getVeranstaltung).toHaveBeenCalled());
	const editButton = await screen.findByRole('button', { name: /bearbeiten/i });
	await fireEvent.click(editButton);
}

describe('Veranstaltungs-Formular — KO-Spielplan-Editor (Issue #67)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 1, name: 'Test-KO-Liga' }
		]);
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getSpielplanTemplate as ReturnType<typeof vi.fn>).mockResolvedValue({
			rows: KO_TEMPLATE_ROWS_4,
			is_custom: false
		});
	});

	it('zeigt für KO-Ligen Begegnungs-/Scheiben-Spalten und korrekte Sieger-/Verlierer-Labels', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);

		await renderAndExpandEditor();

		expect(screen.getAllByText('Scheibe Heim').length).toBeGreaterThan(0);
		expect(screen.getAllByText('Scheibe Gast').length).toBeGreaterThan(0);
		// Runde 3 (Gold-Finale, letzte Runde) bekommt die Sieger der Vorrunde
		expect(screen.getAllByText(/Sieger Heim aus Begegnung/).length).toBeGreaterThan(0);
		// Runde 2 (Bronze-Finale, vorletzte Runde) bekommt die VERLIERER der Vorrunde, nicht die
		// Sieger — _advance_bracket_round (scoring.py) routet Verlierer dorthin.
		expect(screen.getAllByText(/Verlierer Heim aus Begegnung/).length).toBeGreaterThan(0);
		expect(screen.getAllByText(/Verlierer Gast aus Begegnung/).length).toBeGreaterThan(0);
		// Spalte 1 zeigt die Begegnungsnummer, nicht die Scheibe (die hat jetzt eigene Spalten)
		expect(screen.getAllByText('Begegnung').length).toBeGreaterThan(0);
		// Satzsystem-spezifisches Freilos-Feld darf im KO-Zweig nicht vorkommen
		expect(screen.queryByText(/Freilos/)).not.toBeInTheDocument();
	});

	it('speichert den vollen 9-Spalten-Payload für KO-Ligen', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);
		(wettkampfApi.setSpielplanTemplate as ReturnType<typeof vi.fn>).mockResolvedValue({
			rows: KO_TEMPLATE_ROWS_4,
			is_custom: true
		});

		await renderAndExpandEditor();
		const saveButton = screen.getByRole('button', { name: /spielplan-template speichern/i });
		await fireEvent.click(saveButton);

		await waitFor(() => expect(wettkampfApi.setSpielplanTemplate).toHaveBeenCalled());
		const [, , rows] = (wettkampfApi.setSpielplanTemplate as ReturnType<typeof vi.fn>).mock
			.calls[0];
		expect(rows[0]).toMatchObject({ target_home: 3, target_away: 4 });
		expect(rows.some((r: { parent_number: number }) => r.parent_number === 1)).toBe(true);
	});

	it('blockiert das Speichern bei unvollständiger Setzliste in Runde 1 (Client-Validierung)', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);
		// Runde 1: Position 2 doppelt vergeben (Begegnung 1 UND 2 haben home=2), Position 1 fehlt.
		(wettkampfApi.getSpielplanTemplate as ReturnType<typeof vi.fn>).mockResolvedValue({
			rows: [
				{ ...KO_TEMPLATE_ROWS_4[0], home: 2 },
				KO_TEMPLATE_ROWS_4[1],
				KO_TEMPLATE_ROWS_4[2],
				KO_TEMPLATE_ROWS_4[3]
			],
			is_custom: false
		});

		await renderAndExpandEditor();

		const saveButton = screen.getByRole('button', { name: /spielplan-template speichern/i });
		await fireEvent.click(saveButton);

		expect(mockToasts.error).toHaveBeenCalledWith(
			'Runde 1: Jede Startposition muss genau einmal vergeben werden.'
		);
		expect(wettkampfApi.setSpielplanTemplate).not.toHaveBeenCalled();
	});

	it('Satzsystem-Ligen zeigen weiterhin die unveränderte 4-Spalten-Tabelle (Regression)', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung({
				league_mode: 1,
				size: 4
			})
		);
		(wettkampfApi.getSpielplanTemplate as ReturnType<typeof vi.fn>).mockResolvedValue({
			rows: [
				{ number: 1, pair: 1, home: 1, away: 4 },
				{ number: 1, pair: 2, home: 2, away: 3 }
			],
			is_custom: false
		});

		await renderAndExpandEditor();

		expect(screen.queryByText('Scheibe Heim')).not.toBeInTheDocument();
		expect(screen.getAllByText(/Freilos/).length).toBeGreaterThan(0);
	});

	it('Halbfinale bietet alle 4 Viertelfinal-Begegnungen als echte Paarungs-Auswahl an', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung({ size: 8 })
		);
		(wettkampfApi.getSpielplanTemplate as ReturnType<typeof vi.fn>).mockResolvedValue({
			rows: KO_TEMPLATE_ROWS_8,
			is_custom: false
		});

		await renderAndExpandEditor();

		// Runde 2 (Halbfinale) referenziert Runde 1 (Viertelfinale, parent_nr=1, 4 Begegnungen)
		// — hier gibt es eine echte Paarungs-Wahl (siehe Issue #65), also bleibt das Dropdown.
		const hfHeading = screen.getByText('Match 2');
		const hfSection = hfHeading.nextElementSibling as HTMLElement;
		const hfSelects = within(hfSection).getAllByRole('combobox');
		expect(within(hfSelects[0]).getAllByRole('option').length).toBe(4);
		expect(within(hfSelects[1]).getAllByRole('option').length).toBe(4);
	});

	it('Bronze- und Gold-Finale zeigen die Begegnung als Text statt als Dropdown (keine echte Wahl)', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung({ size: 8 })
		);
		(wettkampfApi.getSpielplanTemplate as ReturnType<typeof vi.fn>).mockResolvedValue({
			rows: KO_TEMPLATE_ROWS_8,
			is_custom: false
		});

		await renderAndExpandEditor();

		// Bronze (Runde 3) und Gold (Runde 4) speisen sich strukturell immer aus genau den
		// zwei Halbfinal-Begegnungen — kein Dropdown, nur Anzeige. Nur die Scheibe ist dort
		// noch editierbar.
		const bronzeHeading = screen.getByText('Match 3');
		const bronzeSection = bronzeHeading.nextElementSibling as HTMLElement;
		expect(within(bronzeSection).queryAllByRole('combobox').length).toBe(0);
		expect(within(bronzeSection).getAllByText('Begegnung 1').length).toBeGreaterThan(0);
		expect(within(bronzeSection).getAllByText('Begegnung 2').length).toBeGreaterThan(0);

		const goldHeading = screen.getByText('Match 4');
		const goldSection = goldHeading.nextElementSibling as HTMLElement;
		expect(within(goldSection).queryAllByRole('combobox').length).toBe(0);
		expect(within(goldSection).getAllByText('Begegnung 1').length).toBeGreaterThan(0);
		expect(within(goldSection).getAllByText('Begegnung 2').length).toBeGreaterThan(0);
		// Scheibe bleibt für Bronze/Gold editierbar (number inputs)
		expect(within(goldSection).getAllByRole('spinbutton').length).toBe(2);
	});
});
