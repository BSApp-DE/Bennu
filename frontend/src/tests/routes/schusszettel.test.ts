import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import SchusszettelPage from '../../routes/durchfuehrung/[tag_id]/schusszettel/[match_id]/+page.svelte';
import type {
	Mannschaftsmitglied,
	WettkampfMatch,
	Begegnung,
	Wettkampftag
} from '$lib/api/wettkampf';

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
	{
		id: 1,
		team_id: 5,
		member_id: 1,
		member_name: 'Heim A',
		back_number: 1
	},
	{
		id: 2,
		team_id: 5,
		member_id: 2,
		member_name: 'Heim B',
		back_number: 2
	},
	{
		id: 3,
		team_id: 5,
		member_id: 3,
		member_name: 'Heim C',
		back_number: 3
	}
];
const gastMitglieder: Mannschaftsmitglied[] = [
	{
		id: 4,
		team_id: 6,
		member_id: 4,
		member_name: 'Gast A',
		back_number: 1
	},
	{
		id: 5,
		team_id: 6,
		member_id: 5,
		member_name: 'Gast B',
		back_number: 2
	},
	{
		id: 6,
		team_id: 6,
		member_id: 6,
		member_name: 'Gast C',
		back_number: 3
	}
];

// 5:5 Satzgleichstand: Satz 1+3 Heim, Satz 2+4 Gast, Satz 5 unentschieden
const heimArrows = [
	[10, 10],
	[0, 0],
	[10, 10],
	[0, 0],
	[5, 5]
];
const gastArrows = [
	[0, 0],
	[10, 10],
	[0, 0],
	[10, 10],
	[5, 5]
];

function buildPassen(mitglieder: Mannschaftsmitglied[], arrows: number[][]) {
	const passen = [];
	for (const mm of mitglieder) {
		for (let satz = 0; satz < 5; satz++) {
			passen.push({
				id: mm.id * 10 + satz,
				match_id: 1,
				team_member_id: mm.id,
				member_name: mm.member_name,
				back_number: mm.back_number,
				sequence_number: satz + 1,
				ring_value_arrow1: arrows[satz][0],
				ring_value_arrow2: arrows[satz][1]
			});
		}
	}
	return passen;
}

function baseMatch(overrides: Partial<WettkampfMatch> = {}): WettkampfMatch {
	return {
		id: 1,
		match_day_id: 1,
		number: 1,
		pairing: 1,
		team_id: 5,
		team_name: 'Heim-Team',
		target_number: 1,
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

const wettkampftagKo: Wettkampftag = {
	id: 1,
	event_id: 1,
	event_name: 'KO-Cup',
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
	league_mode: 2
};

function setup(beg: Begegnung, wtag: Wettkampftag, spielplan: Begegnung[] = [beg]) {
	(wettkampfApi.getSchusszettel as ReturnType<typeof vi.fn>).mockResolvedValue(beg);
	(wettkampfApi.getSpielplan as ReturnType<typeof vi.fn>).mockResolvedValue(spielplan);
	(wettkampfApi.getWettkampftag as ReturnType<typeof vi.fn>).mockResolvedValue(wtag);
	(wettkampfApi.listMitglieder as ReturnType<typeof vi.fn>).mockImplementation(
		(_token: string, mannschaftId: number) =>
			Promise.resolve(
				mannschaftId === 5 ? heimMitglieder : mannschaftId === 6 ? gastMitglieder : []
			)
	);
	(wettkampfApi.saveSchusszettel as ReturnType<typeof vi.fn>).mockResolvedValue(beg);
}

describe('Schusszettel Page — KO-Modus Stechen & Bracket-Platzhalter', () => {
	beforeEach(() => {
		vi.clearAllMocks();
	});

	it('zeigt Stechen-Auswahl bei 5:5-Satzgleichstand im KO-Modus', async () => {
		const beg: Begegnung = {
			number: 1,
			pairing: 1,
			match_home: baseMatch({
				id: 1,
				target_number: 1,
				volleys: buildPassen(heimMitglieder, heimArrows)
			}),
			match_away: baseMatch({
				id: 2,
				target_number: 2,
				team_id: 6,
				team_name: 'Gast-Team',
				volleys: buildPassen(gastMitglieder, gastArrows)
			})
		};
		setup(beg, wettkampftagKo);
		render(SchusszettelPage);

		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(screen.getByText('Stechen bei 5:5-Satzgleichstand')).toBeInTheDocument();
		expect(
			screen.getByText('Bitte wähle vor dem Speichern, welche Mannschaft das Stechen gewonnen hat.')
		).toBeInTheDocument();
	});

	it('blockiert Speichern ohne gewählten Stechen-Sieger und gibt frei nach Auswahl', async () => {
		const beg: Begegnung = {
			number: 1,
			pairing: 1,
			match_home: baseMatch({
				id: 1,
				target_number: 1,
				volleys: buildPassen(heimMitglieder, heimArrows)
			}),
			match_away: baseMatch({
				id: 2,
				target_number: 2,
				team_id: 6,
				team_name: 'Gast-Team',
				volleys: buildPassen(gastMitglieder, gastArrows)
			})
		};
		setup(beg, wettkampftagKo);
		render(SchusszettelPage);

		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		const saveBtn = screen.getByRole('button', { name: /Ergebnisse speichern/ });
		expect(saveBtn).toBeDisabled();

		const heimStechenBtn = screen.getByRole('button', { name: /Heim-Team gewinnt das Stechen/ });
		await fireEvent.click(heimStechenBtn);

		expect(saveBtn).not.toBeDisabled();
	});

	it('zeigt gelbe Warnung bei pending Stechen (stechen_ausstehend)', async () => {
		const beg: Begegnung = {
			number: 1,
			pairing: 1,
			match_home: baseMatch({
				id: 1,
				target_number: 1,
				shoot_off_pending: true,
				volleys: buildPassen(heimMitglieder, heimArrows)
			}),
			match_away: baseMatch({
				id: 2,
				target_number: 2,
				team_id: 6,
				team_name: 'Gast-Team',
				shoot_off_pending: true,
				volleys: buildPassen(gastMitglieder, gastArrows)
			})
		};
		setup(beg, wettkampftagKo);
		render(SchusszettelPage);

		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(
			screen.getByText('Stechen ausstehend — bitte hier nachträglich setzen.')
		).toBeInTheDocument();
	});

	it('zeigt "Sieger aus Match X, Begegnung Y" für noch offene Bracket-Plätze', async () => {
		const parentBeg: Begegnung = {
			number: 1,
			pairing: 2,
			match_home: baseMatch({ id: 100, number: 1, pairing: 2, target_number: 1 }),
			match_away: baseMatch({
				id: 101,
				number: 1,
				pairing: 2,
				target_number: 2,
				team_id: 7,
				team_name: 'Andere'
			})
		};
		const beg: Begegnung = {
			number: 2,
			pairing: 1,
			match_home: baseMatch({
				id: 1,
				number: 2,
				pairing: 1,
				target_number: 1,
				team_id: null,
				team_name: null,
				bracket_parent_home_id: 100
			}),
			match_away: baseMatch({
				id: 2,
				number: 2,
				pairing: 1,
				target_number: 2,
				team_id: 6,
				team_name: 'Gast-Team'
			})
		};
		setup(beg, wettkampftagKo, [parentBeg, beg]);
		render(SchusszettelPage);

		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(screen.getByText(/Sieger aus Match 1, Begegnung 2/)).toBeInTheDocument();
	});
});
