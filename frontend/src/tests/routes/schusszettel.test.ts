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
		mannschaft_id: 5,
		vereinsmitglied_id: 1,
		vereinsmitglied_name: 'Heim A',
		rueckennummer: 1
	},
	{
		id: 2,
		mannschaft_id: 5,
		vereinsmitglied_id: 2,
		vereinsmitglied_name: 'Heim B',
		rueckennummer: 2
	},
	{
		id: 3,
		mannschaft_id: 5,
		vereinsmitglied_id: 3,
		vereinsmitglied_name: 'Heim C',
		rueckennummer: 3
	}
];
const gastMitglieder: Mannschaftsmitglied[] = [
	{
		id: 4,
		mannschaft_id: 6,
		vereinsmitglied_id: 4,
		vereinsmitglied_name: 'Gast A',
		rueckennummer: 1
	},
	{
		id: 5,
		mannschaft_id: 6,
		vereinsmitglied_id: 5,
		vereinsmitglied_name: 'Gast B',
		rueckennummer: 2
	},
	{
		id: 6,
		mannschaft_id: 6,
		vereinsmitglied_id: 6,
		vereinsmitglied_name: 'Gast C',
		rueckennummer: 3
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
				mannschaftsmitglied_id: mm.id,
				vereinsmitglied_name: mm.vereinsmitglied_name,
				rueckennummer: mm.rueckennummer,
				lfd_nr: satz + 1,
				ringzahl_pfeil1: arrows[satz][0],
				ringzahl_pfeil2: arrows[satz][1]
			});
		}
	}
	return passen;
}

function baseMatch(overrides: Partial<WettkampfMatch> = {}): WettkampfMatch {
	return {
		id: 1,
		wettkampftag_id: 1,
		nr: 1,
		begegnung: 1,
		mannschaft_id: 5,
		mannschaft_name: 'Heim-Team',
		scheibennummer: 1,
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

const wettkampftagKo: Wettkampftag = {
	id: 1,
	veranstaltung_id: 1,
	veranstaltung_name: 'KO-Cup',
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
	liga_modus: 2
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
			nr: 1,
			begegnung: 1,
			match_home: baseMatch({
				id: 1,
				scheibennummer: 1,
				passen: buildPassen(heimMitglieder, heimArrows)
			}),
			match_away: baseMatch({
				id: 2,
				scheibennummer: 2,
				mannschaft_id: 6,
				mannschaft_name: 'Gast-Team',
				passen: buildPassen(gastMitglieder, gastArrows)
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
			nr: 1,
			begegnung: 1,
			match_home: baseMatch({
				id: 1,
				scheibennummer: 1,
				passen: buildPassen(heimMitglieder, heimArrows)
			}),
			match_away: baseMatch({
				id: 2,
				scheibennummer: 2,
				mannschaft_id: 6,
				mannschaft_name: 'Gast-Team',
				passen: buildPassen(gastMitglieder, gastArrows)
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
			nr: 1,
			begegnung: 1,
			match_home: baseMatch({
				id: 1,
				scheibennummer: 1,
				stechen_ausstehend: true,
				passen: buildPassen(heimMitglieder, heimArrows)
			}),
			match_away: baseMatch({
				id: 2,
				scheibennummer: 2,
				mannschaft_id: 6,
				mannschaft_name: 'Gast-Team',
				stechen_ausstehend: true,
				passen: buildPassen(gastMitglieder, gastArrows)
			})
		};
		setup(beg, wettkampftagKo);
		render(SchusszettelPage);

		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(
			screen.getByText('Stechen ausstehend — bitte hier nachträglich setzen.')
		).toBeInTheDocument();
	});

	it('zeigt "Sieger aus Runde X, Begegnung Y" für noch offene Bracket-Plätze', async () => {
		const parentBeg: Begegnung = {
			nr: 1,
			begegnung: 2,
			match_home: baseMatch({ id: 100, nr: 1, begegnung: 2, scheibennummer: 1 }),
			match_away: baseMatch({
				id: 101,
				nr: 1,
				begegnung: 2,
				scheibennummer: 2,
				mannschaft_id: 7,
				mannschaft_name: 'Andere'
			})
		};
		const beg: Begegnung = {
			nr: 2,
			begegnung: 1,
			match_home: baseMatch({
				id: 1,
				nr: 2,
				begegnung: 1,
				scheibennummer: 1,
				mannschaft_id: null,
				mannschaft_name: null,
				bracket_parent_home_id: 100
			}),
			match_away: baseMatch({
				id: 2,
				nr: 2,
				begegnung: 1,
				scheibennummer: 2,
				mannschaft_id: 6,
				mannschaft_name: 'Gast-Team'
			})
		};
		setup(beg, wettkampftagKo, [parentBeg, beg]);
		render(SchusszettelPage);

		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(screen.getByText(/Sieger aus Runde 1, Begegnung 2/)).toBeInTheDocument();
	});
});
