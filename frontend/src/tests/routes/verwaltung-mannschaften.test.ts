import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import MannschaftenUebersichtPage from '../../routes/verwaltung/mannschaften/+page.svelte';

// Issue #33 — neue vereinsübergreifende Mannschaften-Übersicht.

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'tok',
	user: { id: 1, is_staff: false, username: 'll', email: 'll@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn((perm: string) => perm === 'wettkampf.view_mannschaft'),
	hasGroup: vi.fn((_g: string) => false)
}));
vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));

vi.mock('$lib/stores/einstellungen.svelte', () => ({
	einstellungen: { aktuellesSportjahr: 2025, loaded: true, load: vi.fn() }
}));

vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));

const gotoMock = vi.hoisted(() => vi.fn());
vi.mock('$app/navigation', () => ({ goto: gotoMock }));

vi.mock('$lib/api/wettkampf', () => ({
	wettkampfApi: {
		listVeranstaltungen: vi.fn(),
		listMannschaften: vi.fn(),
		listDisziplinen: vi.fn(() => Promise.resolve([])),
		createMannschaft: vi.fn(),
		deleteMannschaft: vi.fn()
	}
}));
vi.mock('$lib/api/vereinsverwaltung', () => ({
	vereineApi: { listVereine: vi.fn() }
}));

import { wettkampfApi } from '$lib/api/wettkampf';
import { vereineApi } from '$lib/api/vereinsverwaltung';

const VEREIN_A = {
	id: 1,
	name: 'TV Alpha',
	identifier: 'alpha',
	region_id: 1,
	region_name: 'R',
	region_kuerzel_volles: 'R-',
	website: '',
	description: '',
	email: '',
	gegruendet: null,
	logo_url: null
};
const VEREIN_B = {
	id: 2,
	name: 'TV Beta',
	identifier: 'beta',
	region_id: 1,
	region_name: 'R',
	region_kuerzel_volles: 'R-',
	website: '',
	description: '',
	email: '',
	gegruendet: null,
	logo_url: null
};

function mannschaft(overrides = {}) {
	return {
		id: 1,
		club_id: 1,
		club_name: 'TV Alpha',
		sport_year: 2025,
		number: 1,
		event_id: null,
		event_name: null,
		event_phase: null,
		league_id: null,
		league_name: null,
		members_count: 0,
		number_pinned: false,
		number_duplicate: false,
		start_position: null,
		description: '',
		photo_url: null,
		...overrides
	};
}

describe('Mannschaften-Übersicht (/verwaltung/mannschaften)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.initialized = true;
		mockAuth.user = {
			id: 1,
			is_staff: false,
			username: 'll',
			email: 'll@b.de',
			groups: [],
			permissions: []
		};
		mockAuth.hasPermission = vi.fn((perm: string) => perm === 'wettkampf.view_mannschaft');
		mockAuth.hasGroup = vi.fn((_g: string) => false);
		(wettkampfApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([VEREIN_A]);
	});

	it('leitet Ausrichter zu /verwaltung um', async () => {
		mockAuth.hasGroup = vi.fn((g: string) => g === 'Ausrichter');
		render(MannschaftenUebersichtPage);
		await waitFor(() => {
			expect(gotoMock).toHaveBeenCalledWith('/verwaltung');
		});
	});

	it('blendet Vereinsfilter aus, wenn Sportleiter genau einen Verein hat', async () => {
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([VEREIN_A]);
		render(MannschaftenUebersichtPage);
		await waitFor(() => {
			expect(wettkampfApi.listMannschaften).toHaveBeenCalled();
		});
		expect(screen.queryByLabelText('Verein')).not.toBeInTheDocument();
	});

	it('zeigt Vereinsfilter, wenn Sportleiter mehr als einen Verein hat', async () => {
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([VEREIN_A, VEREIN_B]);
		render(MannschaftenUebersichtPage);
		await waitFor(() => {
			expect(screen.getByLabelText('Verein')).toBeInTheDocument();
		});
		expect(screen.getByText('TV Alpha')).toBeInTheDocument();
		expect(screen.getByText('TV Beta')).toBeInTheDocument();
	});

	it('zeigt Vereinsfilter für Ligaleiter auch bei nur einem sichtbaren Verein', async () => {
		mockAuth.hasPermission = vi.fn(
			(perm: string) => perm === 'wettkampf.view_mannschaft' || perm === 'wettkampf.change_liga'
		);
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([VEREIN_A]);
		render(MannschaftenUebersichtPage);
		await waitFor(() => {
			expect(screen.getByLabelText('Verein')).toBeInTheDocument();
		});
	});

	it('"Neu"-Button erscheint erst, wenn genau ein Verein gefiltert ist', async () => {
		mockAuth.hasPermission = vi.fn(
			(perm: string) => perm === 'wettkampf.view_mannschaft' || perm === 'wettkampf.add_mannschaft'
		);
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([VEREIN_A, VEREIN_B]);
		render(MannschaftenUebersichtPage);
		await waitFor(() => {
			expect(screen.getByLabelText('Verein')).toBeInTheDocument();
		});
		expect(screen.queryByText('Neue Mannschaft')).not.toBeInTheDocument();
	});

	it('lädt Mannschaften mit den gewählten Filtern neu', async () => {
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([VEREIN_A]);
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([mannschaft()]);
		render(MannschaftenUebersichtPage);
		await waitFor(() => {
			expect(wettkampfApi.listMannschaften).toHaveBeenCalledWith(
				'tok',
				expect.objectContaining({ club_id: 1, sport_year: 2025 })
			);
		});
	});

	it('Filter "Pool" lädt nur nicht zugeordnete Mannschaften (Issue #63)', async () => {
		const user = userEvent.setup();
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([VEREIN_A]);
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		render(MannschaftenUebersichtPage);
		await waitFor(() => {
			expect(screen.getByLabelText('Veranstaltung')).toBeInTheDocument();
		});

		await user.selectOptions(screen.getByLabelText('Veranstaltung'), 'pool');

		await waitFor(() => {
			const lastCall = (wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mock.calls.at(
				-1
			);
			expect(lastCall?.[1]).toEqual(
				expect.objectContaining({ club_id: 1, sport_year: 2025, pool: true })
			);
			expect(lastCall?.[1]).not.toHaveProperty('event_id');
		});
	});

	it('zurück zu "Alle Veranstaltungen" lädt wieder ohne Pool-Filter (Issue #63)', async () => {
		const user = userEvent.setup();
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([VEREIN_A]);
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		render(MannschaftenUebersichtPage);
		await waitFor(() => {
			expect(screen.getByLabelText('Veranstaltung')).toBeInTheDocument();
		});

		await user.selectOptions(screen.getByLabelText('Veranstaltung'), 'pool');
		await waitFor(() => {
			const lastCall = (wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mock.calls.at(
				-1
			);
			expect(lastCall?.[1]).toEqual(expect.objectContaining({ pool: true }));
		});

		await user.selectOptions(screen.getByLabelText('Veranstaltung'), 'Alle Veranstaltungen');
		await waitFor(() => {
			const lastCall = (wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mock.calls.at(
				-1
			);
			expect(lastCall?.[1]).toEqual(
				expect.objectContaining({ club_id: 1, sport_year: 2025, event_id: undefined })
			);
			expect(lastCall?.[1]).not.toHaveProperty('pool');
		});
	});
});
