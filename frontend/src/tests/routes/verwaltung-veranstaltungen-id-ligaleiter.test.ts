import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import VeranstaltungFormPage from '../../routes/verwaltung/veranstaltungen/[id]/+page.svelte';

// Tests für Issue #10: Veranstaltung.league_managers-Feld entfernt — read-only Anzeige
// der aus der Liga abgeleiteten Ligaleiter-Liste statt Auswahlfeld.

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: {
		id: 1,
		is_staff: true,
		username: 'staff',
		email: 'staff@test.de',
		groups: [],
		permissions: []
	},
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
		params: { id: '10' },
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
		listLigen: vi.fn(),
		getVeranstaltung: vi.fn(),
		listWettkampftage: vi.fn(),
		getSpielplanTemplate: vi.fn(),
		listMannschaften: vi.fn(),
		createVeranstaltung: vi.fn(),
		updateVeranstaltung: vi.fn()
	}
}));
vi.mock('$lib/api/vereinsverwaltung', () => ({
	vereineApi: { listVereine: vi.fn() }
}));
vi.mock('$lib/api/druckvorlagen', () => ({
	druckvorlagenApi: { list: vi.fn() }
}));

import { wettkampfApi } from '$lib/api/wettkampf';
import { vereineApi } from '$lib/api/vereinsverwaltung';
import { druckvorlagenApi } from '$lib/api/druckvorlagen';

function makeVeranstaltung(overrides: Partial<Record<string, unknown>> = {}) {
	return {
		id: 10,
		name: 'Testveranstaltung',
		sport_year: 2026,
		league_id: 1,
		league_name: 'Testliga',
		league_managers: [
			{ id: 1, email: 'primaer@test.de' },
			{ id: 2, email: 'co@test.de' }
		],
		registration_deadline: '2026-06-01',
		size: 4,
		phase: 1,
		has_custom_schedule: false,
		default_templates: [],
		...overrides
	};
}

describe('Veranstaltungs-Formular — Ligaleiter read-only (Issue #10)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 1, name: 'Testliga' }
		]);
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getSpielplanTemplate as ReturnType<typeof vi.fn>).mockResolvedValue(null);
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([]);
	});

	it('zeigt die aus der Liga abgeleiteten Ligaleiter als Badges an, kein Auswahlfeld mehr', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);

		render(VeranstaltungFormPage);

		await waitFor(() => expect(wettkampfApi.getVeranstaltung).toHaveBeenCalled());
		await waitFor(() => expect(screen.getByText('primaer@test.de')).toBeInTheDocument());
		expect(screen.getByText('co@test.de')).toBeInTheDocument();
		expect(screen.queryByRole('combobox', { name: /ligaleiter/i })).not.toBeInTheDocument();
	});

	it('zeigt einen Hinweis, wenn die Liga keinen Ligaleiter hat', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung({ league_managers: [] })
		);

		render(VeranstaltungFormPage);

		await waitFor(() => expect(wettkampfApi.getVeranstaltung).toHaveBeenCalled());
		await waitFor(() => expect(screen.getByText('— keiner —')).toBeInTheDocument());
	});

	it('Speichern schickt kein ligaleiter_id mehr im Payload', async () => {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);
		(wettkampfApi.updateVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);

		render(VeranstaltungFormPage);

		await waitFor(() => expect(wettkampfApi.getVeranstaltung).toHaveBeenCalled());
		const nameInput = await screen.findByLabelText('Bezeichnung');
		const form = nameInput.closest('form')!;
		await fireEvent.submit(form);

		await waitFor(() => expect(wettkampfApi.updateVeranstaltung).toHaveBeenCalled());
		const [, , payload] = (wettkampfApi.updateVeranstaltung as ReturnType<typeof vi.fn>).mock
			.calls[0];
		expect(payload).not.toHaveProperty('ligaleiter_id');
	});
});
