import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import VeranstaltungFormPage from '../../routes/verwaltung/veranstaltungen/[id]/+page.svelte';

// Tests für Issue #84: Checkbox „Ausrichter berechtigt“ je Wettkampftag.
//
// Hinweis: Das Auswählen eines Ausrichters im Anlegen-Formular lässt sich unter happy-dom nicht
// simulieren (bind:value am <select> reagiert dort nicht auf change-Events). Der Pfad „Ausrichter
// gewählt → Checkbox bedienbar → false wird gesendet“ ist daher über das Bearbeiten eines
// bestehenden Wettkampftags abgedeckt, das dieselbe Logik nutzt.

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
		updateVeranstaltung: vi.fn(),
		createWettkampftag: vi.fn(),
		updateWettkampftag: vi.fn()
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
		sportjahr: 2026,
		liga_id: 1,
		liga_name: 'Testliga',
		ligaleiter: [
			{ id: 1, email: 'primaer@test.de' },
			{ id: 2, email: 'co@test.de' }
		],
		meldedeadline: '2026-06-01',
		groesse: 4,
		phase: 1,
		has_custom_spielplan: false,
		standard_vorlagen: [],
		...overrides
	};
}

const HEIM = { id: 5, name: 'TV Heim' };

function makeTag(overrides: Partial<Record<string, unknown>> = {}) {
	return {
		id: 31,
		veranstaltung_id: 10,
		veranstaltung_name: 'Testveranstaltung',
		veranstaltung_phase: 1,
		tag: 1,
		datum: '2026-09-01',
		strasse: '',
		plz: '',
		ortsname: 'Halle',
		ortsinfo: '',
		beginn: '10:00',
		ausrichter_id: 5,
		ausrichter_name: 'TV Heim',
		ausrichter_berechtigt: true,
		total_matches: 0,
		scored_matches: 0,
		liga_modus: 1,
		...overrides
	};
}

describe('Veranstaltungs-Formular — Ausrichter berechtigt (Issue #84)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.user = { ...mockAuth.user, is_staff: true };
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 1, name: 'Testliga' }
		]);
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([HEIM]);
		(wettkampfApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getSpielplanTemplate as ReturnType<typeof vi.fn>).mockResolvedValue(null);
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung()
		);
	});

	async function renderMitTagen(tage: unknown[]) {
		(wettkampfApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue(tage);
		render(VeranstaltungFormPage);
		await waitFor(() => expect(wettkampfApi.getVeranstaltung).toHaveBeenCalled());
	}

	// Das Anlegen-Formular des Wettkampftags (die Seite hat weitere Formulare/Datumsfelder).
	function addTagForm() {
		return document.getElementById('add-tag-save')!.closest('form')!;
	}

	async function openCreateForm() {
		render(VeranstaltungFormPage);
		await waitFor(() => expect(wettkampfApi.getVeranstaltung).toHaveBeenCalled());
		await fireEvent.click(await screen.findByRole('button', { name: /wettkampftag hinzufügen/i }));
		return (await screen.findByLabelText(/für die durchführung berechtigt/i)) as HTMLInputElement;
	}

	it('Anlegen: Checkbox ist ohne Ausrichter angehakt und deaktiviert', async () => {
		const box = await openCreateForm();
		expect(box).toBeChecked();
		expect(box).toBeDisabled();
	});

	it('Anlegen ohne Ausrichter sendet ausrichter_berechtigt true', async () => {
		(wettkampfApi.createWettkampftag as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeTag({ ausrichter_id: null, ausrichter_name: null })
		);
		await openCreateForm();
		await fireEvent.input(addTagForm().querySelector('input[type="date"]') as HTMLInputElement, {
			target: { value: '2026-09-01' }
		});
		await fireEvent.submit(addTagForm());
		await waitFor(() => expect(wettkampfApi.createWettkampftag).toHaveBeenCalled());
		const payload = (wettkampfApi.createWettkampftag as ReturnType<typeof vi.fn>).mock.calls[0][1];
		expect(payload.ausrichter_berechtigt).toBe(true);
	});

	it('Bearbeiten lädt den gespeicherten Wert und sendet Änderungen', async () => {
		(wettkampfApi.updateWettkampftag as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeTag({ ausrichter_berechtigt: true })
		);
		const user = userEvent.setup();
		await renderMitTagen([makeTag({ ausrichter_berechtigt: false })]);
		await fireEvent.click(await screen.findByTitle(/bearbeiten/i));
		const box = (await screen.findByLabelText(
			/für die durchführung berechtigt/i
		)) as HTMLInputElement;
		expect(box).toBeEnabled();
		expect(box).not.toBeChecked();

		await user.click(box);
		await fireEvent.click(document.getElementById('edit-tag-save-31')!);
		await waitFor(() => expect(wettkampfApi.updateWettkampftag).toHaveBeenCalled());
		const payload = (wettkampfApi.updateWettkampftag as ReturnType<typeof vi.fn>).mock.calls[0][2];
		expect(payload.ausrichter_id).toBe(5);
		expect(payload.ausrichter_berechtigt).toBe(true);
	});

	it('Bearbeiten ohne Ausrichter: Checkbox deaktiviert und angehakt, sendet true', async () => {
		(wettkampfApi.updateWettkampftag as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeTag({ ausrichter_id: null, ausrichter_name: null })
		);
		await renderMitTagen([
			makeTag({ ausrichter_id: null, ausrichter_name: null, ausrichter_berechtigt: false })
		]);
		await fireEvent.click(await screen.findByTitle(/bearbeiten/i));
		const box = (await screen.findByLabelText(
			/für die durchführung berechtigt/i
		)) as HTMLInputElement;
		expect(box).toBeDisabled();
		expect(box).toBeChecked();
		await fireEvent.click(document.getElementById('edit-tag-save-31')!);
		await waitFor(() => expect(wettkampfApi.updateWettkampftag).toHaveBeenCalled());
		expect(
			(wettkampfApi.updateWettkampftag as ReturnType<typeof vi.fn>).mock.calls[0][2]
				.ausrichter_berechtigt
		).toBe(true);
	});

	it('Badge „Durchführung durch Ligaleiter" nur bei Ausrichter ohne Berechtigung', async () => {
		await renderMitTagen([
			makeTag({ id: 31, ausrichter_berechtigt: false }),
			makeTag({
				id: 32,
				tag: 2,
				ausrichter_name: 'SV Zwei',
				ausrichter_id: 6,
				ausrichter_berechtigt: true
			}),
			makeTag({
				id: 33,
				tag: 3,
				ausrichter_name: 'SV Drei',
				ausrichter_id: 7,
				ausrichter_berechtigt: undefined
			}),
			makeTag({
				id: 34,
				tag: 4,
				ausrichter_id: null,
				ausrichter_name: null,
				ausrichter_berechtigt: false
			})
		]);
		await screen.findByText('TV Heim');
		expect(screen.getAllByText('Durchführung durch Ligaleiter')).toHaveLength(1);
	});
});
