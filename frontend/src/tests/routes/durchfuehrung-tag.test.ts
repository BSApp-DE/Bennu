import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import DurchfuehrungTagPage from '../../routes/durchfuehrung/[tag_id]/+page.svelte';
import type {
	Begegnung,
	Veranstaltung,
	Wettkampftag,
	WettkampfMatch,
	TabellenEintrag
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
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/'),
		params: { tag_id: '1' },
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
		getWettkampftag: vi.fn(),
		getSpielplan: vi.fn(),
		getVeranstaltung: vi.fn(),
		getTabelle: vi.fn(),
		listWettkampftage: vi.fn(),
		getWettkampftagToken: vi.fn(),
		advanceBracket: vi.fn(),
		createSpielplan: vi.fn(),
		deleteSpielplan: vi.fn(),
		setStartaufstellung: vi.fn()
	}
}));

import { wettkampfApi } from '$lib/api/wettkampf';
import { toasts, toastFromError } from '$lib/stores/toast.svelte';

const wettkampftag: Wettkampftag = {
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
	total_matches: 8,
	scored_matches: 4,
	league_mode: 2
};

const veranstaltung: Veranstaltung = {
	id: 1,
	name: 'KO-Cup',
	sport_year: 2026,
	league_id: 1,
	league_name: 'KO-Liga',
	league_managers: [{ id: 1, email: 'liga@example.com' }],
	registration_deadline: '2026-01-01',
	size: 4,
	phase: 2,
	has_custom_schedule: false
};

const tabelle: TabellenEintrag[] = [];

function makeMatch(overrides: Partial<WettkampfMatch>): WettkampfMatch {
	return {
		id: 1,
		wettkampftag_id: 1,
		nr: 1,
		begegnung: 1,
		mannschaft_id: 1,
		mannschaft_name: 'Verein A 1',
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

function makeBegegnungen(opts: { round1Scored: boolean; round1Stechen?: boolean }): Begegnung[] {
	const r1Home = makeMatch({
		id: 1,
		nr: 1,
		begegnung: 1,
		scheibennummer: 1,
		mannschaft_id: 1,
		mannschaft_name: 'Verein A 1',
		matchpunkte: opts.round1Scored ? 2 : null,
		satzpunkte: opts.round1Scored ? 6 : null,
		stechen_ausstehend: opts.round1Stechen ?? false
	});
	const r1Away = makeMatch({
		id: 2,
		nr: 1,
		begegnung: 1,
		scheibennummer: 2,
		mannschaft_id: 2,
		mannschaft_name: 'Verein B 1',
		matchpunkte: opts.round1Scored ? 0 : null,
		satzpunkte: opts.round1Scored ? 4 : null,
		stechen_ausstehend: opts.round1Stechen ?? false
	});
	const r2Home = makeMatch({
		id: 3,
		nr: 2,
		begegnung: 1,
		scheibennummer: 1,
		mannschaft_id: null,
		mannschaft_name: null,
		bracket_parent_home_id: 1
	});
	const r2Away = makeMatch({
		id: 4,
		nr: 2,
		begegnung: 1,
		scheibennummer: 2,
		mannschaft_id: null,
		mannschaft_name: null,
		bracket_parent_away_id: 1
	});

	return [
		{ nr: 1, begegnung: 1, match_home: r1Home, match_away: r1Away },
		{ nr: 2, begegnung: 1, match_home: r2Home, match_away: r2Away }
	];
}

describe('Durchführung Wettkampftag-Detail — Bracket fortschalten', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.hasPermission.mockReturnValue(true);
		mockAuth.user.is_staff = true;
		(wettkampfApi.getWettkampftag as ReturnType<typeof vi.fn>).mockResolvedValue(wettkampftag);
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(veranstaltung);
		(wettkampfApi.getTabelle as ReturnType<typeof vi.fn>).mockResolvedValue(tabelle);
		(wettkampfApi.getWettkampftagToken as ReturnType<typeof vi.fn>).mockRejectedValue(
			new Error('not found')
		);
		(wettkampfApi.advanceBracket as ReturnType<typeof vi.fn>).mockResolvedValue({
			advanced_rounds: 2,
			updated_matches: [3, 4]
		});
	});

	it('shows the "Nächstes Match freischalten"-Button when round 1 is fully scored', async () => {
		(wettkampfApi.getSpielplan as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeBegegnungen({ round1Scored: true })
		);
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(screen.getByRole('button', { name: /Nächstes Match freischalten/ })).toBeInTheDocument();
	});

	it('does not show the button when round 1 is not yet fully scored', async () => {
		(wettkampfApi.getSpielplan as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeBegegnungen({ round1Scored: false })
		);
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(
			screen.queryByRole('button', { name: /Nächstes Match freischalten/ })
		).not.toBeInTheDocument();
	});

	it('disables the button when a Stechen is pending', async () => {
		(wettkampfApi.getSpielplan as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeBegegnungen({ round1Scored: true, round1Stechen: true })
		);
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		const button = screen.getByRole('button', { name: /Nächstes Match freischalten/ });
		expect(button).toBeDisabled();
	});

	it('calls advanceBracket and shows a success toast on click', async () => {
		(wettkampfApi.getSpielplan as ReturnType<typeof vi.fn>)
			.mockResolvedValueOnce(makeBegegnungen({ round1Scored: true }))
			.mockResolvedValueOnce(makeBegegnungen({ round1Scored: true }));
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		const button = screen.getByRole('button', { name: /Nächstes Match freischalten/ });
		await fireEvent.click(button);

		await waitFor(() => expect(wettkampfApi.advanceBracket).toHaveBeenCalledWith('token', 1));
		expect(toasts.success).toHaveBeenCalledWith(expect.stringContaining('2'));
	});

	it('shows an error toast when advanceBracket fails', async () => {
		(wettkampfApi.getSpielplan as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeBegegnungen({ round1Scored: true })
		);
		(wettkampfApi.advanceBracket as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('fail'));
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		const button = screen.getByRole('button', { name: /Nächstes Match freischalten/ });
		await fireEvent.click(button);

		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
	});
});
