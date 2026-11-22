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

// Matchpunkte in der Ergebniszusammenfassung: je Seite ein eigenes Badge (wie im Spielplan) —
// Sieger grün, Verlierer rot, bei Unentschieden beide grau.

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
		member_name: 'Uwe Köhler',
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

// Pro Satz: Summe je Schütze-Paar (Pfeil1 + Pfeil2) für alle drei Schützen einer Seite.
function buildPassen(mitglieder: Mannschaftsmitglied[], satzRinge: number[]) {
	return mitglieder.flatMap((mm) =>
		satzRinge.map((ring, i) => ({
			id: mm.id * 10 + i,
			match_id: 1,
			team_member_id: mm.id,
			member_name: mm.member_name,
			back_number: mm.back_number,
			sequence_number: i + 1,
			ring_value_arrow1: ring,
			ring_value_arrow2: ring
		}))
	);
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

function begegnung(heimRinge: number[], gastRinge: number[]): Begegnung {
	return {
		number: 1,
		pairing: 1,
		match_home: baseMatch({ id: 1, volleys: buildPassen(heimMitglieder, heimRinge) }),
		match_away: baseMatch({
			id: 2,
			target_number: 6,
			team_id: 6,
			team_name: 'Gast-Team',
			volleys: buildPassen(gastMitglieder, gastRinge)
		})
	};
}

async function renderMit(beg: Begegnung) {
	(wettkampfApi.getSchusszettel as ReturnType<typeof vi.fn>).mockResolvedValue(beg);
	(wettkampfApi.getSpielplan as ReturnType<typeof vi.fn>).mockResolvedValue([beg]);
	(wettkampfApi.getWettkampftag as ReturnType<typeof vi.fn>).mockResolvedValue(wettkampftag);
	(wettkampfApi.listMitglieder as ReturnType<typeof vi.fn>).mockImplementation(
		(_token: string, mannschaftId: number) =>
			Promise.resolve(
				mannschaftId === 5 ? heimMitglieder : mannschaftId === 6 ? gastMitglieder : []
			)
	);
	render(SchusszettelPage);
	await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
}

describe('Schusszettel Page — Matchpunkte als zwei Badges', () => {
	beforeEach(() => vi.clearAllMocks());

	it('Heim gewinnt: Heim-Badge grün, Gast-Badge rot', async () => {
		await renderMit(begegnung([10, 10, 10, 10, 10], [5, 5, 5, 5, 5]));
		const heim = screen.getByTestId('mp-heim');
		const gast = screen.getByTestId('mp-gast');
		expect(heim).toHaveTextContent('2');
		expect(heim).toHaveClass('text-bg-success');
		expect(gast).toHaveTextContent('0');
		expect(gast).toHaveClass('text-bg-danger');
	});

	it('Gast gewinnt: Heim-Badge rot, Gast-Badge grün', async () => {
		await renderMit(begegnung([5, 5, 5, 5, 5], [10, 10, 10, 10, 10]));
		expect(screen.getByTestId('mp-heim')).toHaveClass('text-bg-danger');
		expect(screen.getByTestId('mp-gast')).toHaveClass('text-bg-success');
	});

	it('Unentschieden (5:5 Satzpunkte): beide Badges grau mit 1', async () => {
		await renderMit(begegnung([10, 5, 8, 8, 8], [5, 10, 8, 8, 8]));
		const heim = screen.getByTestId('mp-heim');
		const gast = screen.getByTestId('mp-gast');
		expect(heim).toHaveTextContent('1');
		expect(heim).toHaveClass('text-bg-secondary');
		expect(gast).toHaveTextContent('1');
		expect(gast).toHaveClass('text-bg-secondary');
	});

	it('noch nicht gewertet: Platzhalter statt Badges', async () => {
		// Nur ein Satz erfasst → noch kein Matchergebnis
		await renderMit(begegnung([10], [5]));
		expect(screen.queryByTestId('mp-heim')).not.toBeInTheDocument();
		expect(screen.getByText('— : — MP')).toBeInTheDocument();
	});
});
