import { render, screen, waitFor } from '@testing-library/svelte';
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

// Regressionstest: Ein frisch angelegtes Match ohne jemals zugeordnete Schützen (beide Seiten
// mit passen: []) darf beim ersten "Weiter zur Eingabe" NICHT den Schützenwechsel-Dialog aus
// Issue #139 zeigen — die Erstauswahl ist keine "Änderung", es gibt nichts zu verlieren. Vorher
// blockierte das den E2E-Kernprozess-Test (Timeout auf `.cell-active`, siehe CI-Log).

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

const beg: Begegnung = {
	nr: 1,
	begegnung: 1,
	match_home: baseMatch({ id: 1, scheibennummer: 5 }),
	match_away: baseMatch({
		id: 2,
		scheibennummer: 6,
		mannschaft_id: 6,
		mannschaft_name: 'Gast-Team'
	})
};

describe('Schusszettel Page — Erstauswahl bei frischem Match (Regression zu Issue #139)', () => {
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

	it('springt ohne Dialog direkt zur Eingabe, wenn zum ersten Mal Schützen ausgewählt werden', async () => {
		const user = userEvent.setup();
		render(SchusszettelPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		for (const name of ['Heim A', 'Heim B', 'Heim C', 'Gast A', 'Gast B', 'Gast C']) {
			await user.click(screen.getByRole('button', { name: new RegExp(name) }));
		}
		await user.click(screen.getByRole('button', { name: /Weiter zur Eingabe/i }));

		expect(screen.queryByText('Schützen geändert')).not.toBeInTheDocument();
		await waitFor(() => expect(screen.getByTestId('cursor-status')).toBeInTheDocument());
	});
});
