import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import SchusszettelPage from '../../routes/durchfuehrung/[tag_id]/schusszettel/[match_id]/+page.svelte';
import { reactiveAuthMock } from '../mocks/authReactive.svelte';
import type { Begegnung, Wettkampftag, WettkampfMatch } from '$lib/api/wettkampf';

// Regression-Test für Issue #134: Der $effect, der loadData() beim Mount/bei
// Änderung von matchId aufruft, las auth.accessToken ungewollt vor dem ersten
// await mit — jeder Hintergrund-Token-Refresh (Access-Token-TTL 15min) hat
// dadurch mitten in der Schusszettel-Eingabe einen kompletten Reload
// ausgelöst (Eingabe-State zurückgesetzt, teils "invalid token" durch
// überlappende Refresh-Token-Rotation). Fix: loadData() im Effect über
// untrack() aufrufen (siehe +page.svelte, analog zum dokumentierten
// DruckModal-Muster in CLAUDE.md).

vi.mock('$lib/stores/auth.svelte', async () => {
	const { reactiveAuthMock } = await import('../mocks/authReactive.svelte');
	return { auth: reactiveAuthMock };
});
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
	match_home: baseMatch({ id: 1, scheibennummer: 1 }),
	match_away: baseMatch({
		id: 2,
		scheibennummer: 2,
		mannschaft_id: 6,
		mannschaft_name: 'Gast-Team'
	})
};

describe('Schusszettel Page — Token-Refresh während der Eingabe (Issue #134)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		reactiveAuthMock.accessToken = 'token';
		reactiveAuthMock.initialized = true;
		(wettkampfApi.getSchusszettel as ReturnType<typeof vi.fn>).mockResolvedValue(beg);
		(wettkampfApi.getSpielplan as ReturnType<typeof vi.fn>).mockResolvedValue([beg]);
		(wettkampfApi.getWettkampftag as ReturnType<typeof vi.fn>).mockResolvedValue(wettkampftag);
		(wettkampfApi.listMitglieder as ReturnType<typeof vi.fn>).mockResolvedValue([]);
	});

	it('lädt die Begegnung nicht neu, wenn sich nach einem Hintergrund-Refresh nur der Access-Token ändert', async () => {
		render(SchusszettelPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(wettkampfApi.getSchusszettel).toHaveBeenCalledTimes(1);

		// Simuliert, was auth.svelte.ts nach einem stillen Token-Refresh im Hintergrund tut:
		// nur der Access-Token wechselt, matchId bleibt unverändert.
		reactiveAuthMock.accessToken = 'neuer-token-nach-refresh';
		await new Promise((resolve) => setTimeout(resolve, 0));

		expect(wettkampfApi.getSchusszettel).toHaveBeenCalledTimes(1);
	});
});
