import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import SchusszettelPage from '../../routes/durchfuehrung/[tag_id]/schusszettel/[match_id]/+page.svelte';
import type {
	Mannschaftsmitglied,
	WettkampfMatch,
	Begegnung,
	Wettkampftag
} from '$lib/api/wettkampf';

// Feature-Test für Issue #139: Bei geänderter Schützenauswahl nach bereits
// erfolgter Eingabe wird jetzt ein Dialog gezeigt (Neu eingeben / Übernehmen /
// Abbrechen) statt automatisch zu löschen. "Übernehmen" ordnet die
// vorhandenen Pfeilwerte strikt positionsbasiert dem neuen Schützen zu.

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { is_staff: true, username: 'staff', email: 'a@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn(() => true),
	hasGroup: vi.fn(() => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/'),
		params: { tag_id: '1', match_id: '10' },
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
		getSchusszettel: vi.fn(),
		getSpielplan: vi.fn(),
		getWettkampftag: vi.fn(),
		listMitglieder: vi.fn(),
		saveSchusszettel: vi.fn()
	}
}));

import { wettkampfApi } from '$lib/api/wettkampf';

// 4. Mitglied ("Neuer Schuetze") ist zu Beginn NICHT Teil der Aufstellung -
// wird im Test als Ersatz für Position 3 (idx 2) ausgewählt.
const heimMitglieder: Mannschaftsmitglied[] = [
	{
		id: 1,
		team_id: 5,
		member_id: 1,
		member_name: 'Uwe Koehler',
		back_number: 1
	},
	{
		id: 2,
		team_id: 5,
		member_id: 2,
		member_name: 'Vera Mayer',
		back_number: 2
	},
	{
		id: 3,
		team_id: 5,
		member_id: 3,
		member_name: 'Walter Fuchs',
		back_number: 3
	},
	{
		id: 7,
		team_id: 5,
		member_id: 7,
		member_name: 'Neuer Schuetze',
		back_number: 4
	}
];
const gastMitglieder: Mannschaftsmitglied[] = [
	{
		id: 4,
		team_id: 6,
		member_id: 4,
		member_name: 'Erik Schneider',
		back_number: 1
	},
	{
		id: 5,
		team_id: 6,
		member_id: 5,
		member_name: 'Franziska Meyer',
		back_number: 2
	},
	{
		id: 6,
		team_id: 6,
		member_id: 6,
		member_name: 'Georg Schulz',
		back_number: 3
	}
];

// Passen mit unterschiedlichen, eindeutigen Pfeilwerten je Position, damit die
// positionsbasierte Übernahme nachweisbar ist: Position 0 (Uwe) -> 9/8,
// Position 1 (Vera) -> 7/6, Position 2 (Walter) -> 5/4.
function buildPassen(mitglieder: Mannschaftsmitglied[], firstArrows: [number, number][]) {
	return mitglieder.map((mm, i) => ({
		id: mm.id,
		match_id: 1,
		team_member_id: mm.id,
		member_name: mm.member_name,
		back_number: mm.back_number,
		sequence_number: 1,
		ring_value_arrow1: firstArrows[i][0],
		ring_value_arrow2: firstArrows[i][1]
	}));
}

function baseMatch(overrides: Partial<WettkampfMatch> = {}): WettkampfMatch {
	return {
		id: 1,
		match_day_id: 1,
		number: 1,
		pairing: 1,
		team_id: 5,
		team_name: 'Heim-Team',
		target_number: 5,
		set_points: null,
		match_points: null,
		penalty_points_set1: 0,
		penalty_points_set2: 0,
		penalty_points_set3: 0,
		penalty_points_set4: 0,
		penalty_points_set5: 0,
		volleys: [],
		bracket_parent_home_id: null,
		bracket_parent_away_id: null,
		advantage_home: null,
		shoot_off_pending: false,
		...overrides
	};
}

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
	total_matches: 1,
	scored_matches: 0,
	league_mode: 1
};

const beg: Begegnung = {
	number: 1,
	pairing: 1,
	match_home: baseMatch({
		id: 1,
		target_number: 5,
		volleys: buildPassen(heimMitglieder.slice(0, 3), [
			[9, 8],
			[7, 6],
			[5, 4]
		])
	}),
	match_away: baseMatch({
		id: 2,
		target_number: 6,
		team_id: 6,
		team_name: 'Gast-Team',
		volleys: buildPassen(gastMitglieder, [
			[1, 1],
			[1, 1],
			[1, 1]
		])
	})
};

async function renderInEingabePhase() {
	render(SchusszettelPage);
	await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
	await waitFor(() => expect(screen.getByTestId('cursor-status')).toBeInTheDocument());
}

async function wechsleSchuetzeUndKlickeWeiter(user: ReturnType<typeof userEvent.setup>) {
	// Zurück zur Auswahl
	await user.click(screen.getByRole('button', { name: /Schützen ändern/i }));
	// Position 2 (Walter Fuchs) abwählen, "Neuer Schuetze" stattdessen wählen
	await user.click(screen.getByRole('button', { name: /Walter Fuchs/i }));
	await user.click(screen.getByRole('button', { name: /Neuer Schuetze/i }));
	await user.click(screen.getByRole('button', { name: /Weiter zur Eingabe/i }));
}

describe('Schusszettel Page — Dialog bei Schützenwechsel (Issue #139)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(wettkampfApi.getSchusszettel as ReturnType<typeof vi.fn>).mockResolvedValue(beg);
		(wettkampfApi.getSpielplan as ReturnType<typeof vi.fn>).mockResolvedValue([beg]);
		(wettkampfApi.getWettkampftag as ReturnType<typeof vi.fn>).mockResolvedValue(wettkampftag);
		(wettkampfApi.listMitglieder as ReturnType<typeof vi.fn>).mockImplementation(
			(_token: string, mannschaftId: number) =>
				Promise.resolve(
					mannschaftId === 5 ? heimMitglieder : mannschaftId === 6 ? gastMitglieder : []
				)
		);
		(wettkampfApi.saveSchusszettel as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
	});

	it('zeigt bei geänderter Auswahl einen Dialog statt automatisch zu löschen', async () => {
		const user = userEvent.setup();
		await renderInEingabePhase();

		await user.click(screen.getByRole('button', { name: /Schützen ändern/i }));
		await user.click(screen.getByRole('button', { name: /Walter Fuchs/i }));
		await user.click(screen.getByRole('button', { name: /Neuer Schuetze/i }));
		await user.click(screen.getByRole('button', { name: /Weiter zur Eingabe/i }));

		expect(screen.getByText('Schützen geändert')).toBeInTheDocument();
		expect(wettkampfApi.saveSchusszettel).not.toHaveBeenCalled();
	});

	it('Option "Neu eingeben" leert alle Pfeilwerte und speichert leere Passen im Backend', async () => {
		const user = userEvent.setup();
		await renderInEingabePhase();
		await wechsleSchuetzeUndKlickeWeiter(user);

		await user.click(screen.getByRole('button', { name: 'Neu eingeben' }));

		await waitFor(() => expect(wettkampfApi.saveSchusszettel).toHaveBeenCalledOnce());
		const call = (wettkampfApi.saveSchusszettel as ReturnType<typeof vi.fn>).mock.calls[0][1];
		expect(
			call.match_home.volleys.every(
				(p: { ring_value_arrow1: unknown }) => p.ring_value_arrow1 === null
			)
		).toBe(true);

		// Cursor startet nach Löschen wieder am Anfang (Heim, Position 0 = Uwe)
		const status = within(screen.getByTestId('cursor-status'));
		expect(status.getByText('Uwe Koehler')).toBeInTheDocument();

		// Position 2 (jetzt "Neuer Schuetze") zeigt keinen alten Wert mehr
		expect(screen.getByText('Neuer Schuetze')).toBeInTheDocument();
		expect(screen.queryByText('5')).not.toBeInTheDocument();
	});

	it('Option "Übernehmen" behält Pfeilwerte positionsbasiert für den neuen Schützen', async () => {
		const user = userEvent.setup();
		await renderInEingabePhase();
		await wechsleSchuetzeUndKlickeWeiter(user);

		await user.click(screen.getByRole('button', { name: 'Übernehmen' }));

		expect(wettkampfApi.saveSchusszettel).not.toHaveBeenCalled();

		// Cursor steht wieder am Anfang (Heim, Position 0) - Position 2
		// (jetzt "Neuer Schuetze") per Klick auf die entsprechende Zelle prüfen.
		const cell = screen.getAllByText('5')[0]; // Position 2, Satz1 Pfeil1 = 5 (Walters alter Wert)
		expect(cell).toBeInTheDocument();

		const status = within(screen.getByTestId('cursor-status'));
		expect(status.getByText('Uwe Koehler')).toBeInTheDocument();
	});

	it('Option "Abbrechen" ändert nichts und bleibt in der Auswahl-Phase', async () => {
		const user = userEvent.setup();
		await renderInEingabePhase();
		await user.click(screen.getByRole('button', { name: /Schützen ändern/i }));
		await user.click(screen.getByRole('button', { name: /Walter Fuchs/i }));
		await user.click(screen.getByRole('button', { name: /Neuer Schuetze/i }));
		await user.click(screen.getByRole('button', { name: /Weiter zur Eingabe/i }));

		await user.click(screen.getByRole('button', { name: /Abbrechen/i }));

		expect(wettkampfApi.saveSchusszettel).not.toHaveBeenCalled();
		expect(screen.queryByText('Schützen geändert')).not.toBeInTheDocument();
		// Weiterhin in Auswahl-Phase (Auswahl-Buttons noch da)
		expect(screen.getByRole('button', { name: /Weiter zur Eingabe/i })).toBeInTheDocument();
	});
});
