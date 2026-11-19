import { render, screen, waitFor, fireEvent, within } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import SchusszettelPage from '../../routes/durchfuehrung/[tag_id]/schusszettel/[match_id]/+page.svelte';
import type {
	Mannschaftsmitglied,
	WettkampfMatch,
	Begegnung,
	Wettkampftag
} from '$lib/api/wettkampf';

// Regression/Feature-Test für Issue #137: Beide Schusszettel (Heim + Gast) einer
// Begegnung werden auf derselben Seite untereinander angezeigt (siehe Screenshot im
// Ticket). Taste "-" soll den Cursor unabhängig von der aktuellen Position direkt zum
// ersten Pfeil des ersten Schützen des jeweils ANDEREN Schusszettels springen lassen.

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

const heimMitglieder: Mannschaftsmitglied[] = [
	{ id: 1, team_id: 5, member_id: 1, member_name: 'Uwe Köhler', back_number: 1 },
	{ id: 2, team_id: 5, member_id: 2, member_name: 'Vera Mayer', back_number: 2 },
	{ id: 3, team_id: 5, member_id: 3, member_name: 'Walter Fuchs', back_number: 3 }
];
const gastMitglieder: Mannschaftsmitglied[] = [
	{ id: 4, team_id: 6, member_id: 4, member_name: 'Erik Schneider', back_number: 1 },
	{ id: 5, team_id: 6, member_id: 5, member_name: 'Franziska Meyer', back_number: 2 },
	{ id: 6, team_id: 6, member_id: 6, member_name: 'Georg Schulz', back_number: 3 }
];

function buildPassen(mitglieder: Mannschaftsmitglied[]) {
	// Ein Eintrag pro Schütze genügt, damit initTeamState alle 3 als "gesehen" führt
	// und die Eingabe-Phase erreicht wird (Werte selbst sind für diesen Test irrelevant).
	return mitglieder.map((mm, i) => ({
		id: mm.id,
		match_id: 1,
		mannschaftsmitglied_id: mm.id,
		vereinsmitglied_name: mm.member_name,
		rueckennummer: mm.back_number,
		lfd_nr: 1,
		ringzahl_pfeil1: null,
		ringzahl_pfeil2: null
	}));
}

function baseMatch(overrides: Partial<WettkampfMatch> = {}): WettkampfMatch {
	return {
		id: 1,
		wettkampftag_id: 1,
		nr: 1,
		begegnung: 1,
		mannschaft_id: 5,
		mannschaft_name: 'Heim-Team',
		scheibennummer: 5,
		satzpunkte: null,
		matchpunkte: null,
		strafpunkte_satz1: 0,
		strafpunkte_satz2: 0,
		strafpunkte_satz3: 0,
		strafpunkte_satz4: 0,
		strafpunkte_satz5: 0,
		passen: [],
		bracket_parent_home_id: null,
		bracket_parent_away_id: null,
		vorteil_heim: null,
		stechen_ausstehend: false,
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
	nr: 1,
	begegnung: 1,
	match_home: baseMatch({ id: 1, scheibennummer: 5, passen: buildPassen(heimMitglieder) }),
	match_away: baseMatch({
		id: 2,
		scheibennummer: 6,
		mannschaft_id: 6,
		mannschaft_name: 'Gast-Team',
		passen: buildPassen(gastMitglieder)
	})
};

describe('Schusszettel Page — Wechsel zum anderen Schusszettel per Taste "-" (Issue #137)', () => {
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
	});

	it('springt von Heim (nicht am Anfang) direkt zu Pfeil 1 / Schütze 1 des Gast-Schusszettels', async () => {
		render(SchusszettelPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		const status = within(screen.getByTestId('cursor-status'));

		// Startzustand: Heim, Schütze 1 (Uwe Köhler), Satz 1, Pfeil 1
		expect(status.getByText('Uwe Köhler')).toBeInTheDocument();
		expect(status.getByText('Satz 1 · Pfeil 1')).toBeInTheDocument();

		// Eine Ziffer eingeben -> Cursor rückt innerhalb Heim vor (Pfeil 2), damit der
		// Sprung per "-" nachweislich NICHT einfach an der bisherigen Position bleibt.
		await fireEvent.keyDown(window, { key: '9' });
		expect(status.getByText('Satz 1 · Pfeil 2')).toBeInTheDocument();

		await fireEvent.keyDown(window, { key: '-' });

		expect(status.getByText('Erik Schneider')).toBeInTheDocument();
		expect(status.getByText('Satz 1 · Pfeil 1')).toBeInTheDocument();
	});

	it('springt von Gast zurück zu Pfeil 1 / Schütze 1 des Heim-Schusszettels', async () => {
		render(SchusszettelPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		const status = within(screen.getByTestId('cursor-status'));

		await fireEvent.keyDown(window, { key: '-' });
		expect(status.getByText('Erik Schneider')).toBeInTheDocument();

		await fireEvent.keyDown(window, { key: '9' });
		expect(status.getByText('Satz 1 · Pfeil 2')).toBeInTheDocument();

		await fireEvent.keyDown(window, { key: '-' });
		expect(status.getByText('Uwe Köhler')).toBeInTheDocument();
		expect(status.getByText('Satz 1 · Pfeil 1')).toBeInTheDocument();
	});
});
