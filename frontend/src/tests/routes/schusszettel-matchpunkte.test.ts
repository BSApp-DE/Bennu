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
		mannschaft_id: 5,
		vereinsmitglied_id: 1,
		vereinsmitglied_name: 'Uwe Köhler',
		rueckennummer: 1
	},
	{
		id: 2,
		mannschaft_id: 5,
		vereinsmitglied_id: 2,
		vereinsmitglied_name: 'Vera Mayer',
		rueckennummer: 2
	},
	{
		id: 3,
		mannschaft_id: 5,
		vereinsmitglied_id: 3,
		vereinsmitglied_name: 'Walter Fuchs',
		rueckennummer: 3
	}
];
const gastMitglieder: Mannschaftsmitglied[] = [
	{
		id: 4,
		mannschaft_id: 6,
		vereinsmitglied_id: 4,
		vereinsmitglied_name: 'Erik Schneider',
		rueckennummer: 1
	},
	{
		id: 5,
		mannschaft_id: 6,
		vereinsmitglied_id: 5,
		vereinsmitglied_name: 'Franziska Meyer',
		rueckennummer: 2
	},
	{
		id: 6,
		mannschaft_id: 6,
		vereinsmitglied_id: 6,
		vereinsmitglied_name: 'Georg Schulz',
		rueckennummer: 3
	}
];

// Pro Satz: Summe je Schütze-Paar (Pfeil1 + Pfeil2) für alle drei Schützen einer Seite.
function buildPassen(mitglieder: Mannschaftsmitglied[], satzRinge: number[]) {
	return mitglieder.flatMap((mm) =>
		satzRinge.map((ring, i) => ({
			id: mm.id * 10 + i,
			match_id: 1,
			mannschaftsmitglied_id: mm.id,
			vereinsmitglied_name: mm.vereinsmitglied_name,
			rueckennummer: mm.rueckennummer,
			lfd_nr: i + 1,
			ringzahl_pfeil1: ring,
			ringzahl_pfeil2: ring
		}))
	);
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
	total_matches: 1,
	scored_matches: 0,
	liga_modus: 1
};

function begegnung(heimRinge: number[], gastRinge: number[]): Begegnung {
	return {
		nr: 1,
		begegnung: 1,
		match_home: baseMatch({ id: 1, passen: buildPassen(heimMitglieder, heimRinge) }),
		match_away: baseMatch({
			id: 2,
			scheibennummer: 6,
			mannschaft_id: 6,
			mannschaft_name: 'Gast-Team',
			passen: buildPassen(gastMitglieder, gastRinge)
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
