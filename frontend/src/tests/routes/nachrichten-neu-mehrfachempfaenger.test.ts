import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import NachrichtNeuPage from '../../routes/nachrichten/neu/+page.svelte';
import type { EmpfaengerOption } from '$lib/api/nachrichten';
import type { Veranstaltung } from '$lib/api/wettkampf';

// Issue #132: Chip-basierte Mehrfachempfänger-Auswahl für Ligaleiter/Admin + Kontext-Presets
// über Query-Params (nur als UI-Hinweis, tatsächliche Liste kommt immer vom Backend).

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	isAuthenticated: true,
	accessToken: 'token',
	user: { id: 1, is_staff: false, username: 'll', email: 'll@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn(() => true)
}));

let mockSearchParams = new URLSearchParams();

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/stores', () => ({
	page: readable({
		get url() {
			return { searchParams: mockSearchParams } as unknown as URL;
		},
		params: {},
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
vi.mock('$lib/api/nachrichten', () => ({
	nachrichtenApi: {
		empfaengerOptionen: vi.fn(),
		vereinEmpfaenger: vi.fn(),
		create: vi.fn(),
		broadcast: vi.fn()
	}
}));
vi.mock('$lib/api/wettkampf', () => ({
	wettkampfApi: { listVeranstaltungen: vi.fn() }
}));

import { nachrichtenApi } from '$lib/api/nachrichten';
import { wettkampfApi } from '$lib/api/wettkampf';

const mockOptionen: EmpfaengerOption[] = [
	{ id: 2, username: 'sportleiterA' },
	{ id: 3, username: 'sportleiterB' }
];
const mockVeranstaltungen: Veranstaltung[] = [
	{
		id: 10,
		name: 'Bundesliga 2026',
		sport_year: 2026,
		league_id: 5,
		league_name: 'Bundesliga',
		league_managers: [{ id: 1, email: 'll@test.de' }],
		registration_deadline: '2026-06-01',
		size: 8,
		phase: 1,
		has_custom_schedule: false
	}
];

describe('Neue Nachricht — Mehrfachempfänger (Ligaleiter/Admin)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockSearchParams = new URLSearchParams();
		mockAuth.user = {
			id: 1,
			is_staff: false,
			username: 'll',
			email: 'll@b.de',
			groups: [],
			permissions: []
		};
		mockAuth.hasPermission.mockReturnValue(true);
		(nachrichtenApi.empfaengerOptionen as ReturnType<typeof vi.fn>).mockResolvedValue(mockOptionen);
		(nachrichtenApi.vereinEmpfaenger as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue(
			mockVeranstaltungen
		);
	});

	it('zeigt die Chip-Auswahl statt des Einzel-Selects für Ligaleiter', async () => {
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(document.getElementById('empfaenger')).not.toBeInTheDocument();
		expect(screen.getByLabelText(/empfänger/i)).toBeInTheDocument();
	});

	it('fügt einen Empfänger per Auswahl als Chip hinzu und entfernt ihn wieder', async () => {
		const user = userEvent.setup();
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		// Bewusst die zweite Option wählen
		await user.selectOptions(screen.getByLabelText(/empfänger/i), '3');
		expect(screen.getByRole('button', { name: /sportleiterB entfernen/i })).toBeInTheDocument();

		await user.click(screen.getByRole('button', { name: /sportleiterB entfernen/i }));
		expect(
			screen.queryByRole('button', { name: /sportleiterB entfernen/i })
		).not.toBeInTheDocument();
	});

	it('verhindert doppelte Chips (bereits gewählte Option verschwindet aus der Auswahl)', async () => {
		const user = userEvent.setup();
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.selectOptions(screen.getByLabelText(/empfänger/i), '3');
		const select = screen.getByLabelText(/empfänger/i) as HTMLSelectElement;
		const werte = Array.from(select.options).map((o) => o.value);
		expect(werte).not.toContain('3');
	});

	it('lädt Empfänger-Preset aus verein_id + empfaengerrolle vom Backend (nicht aus der URL)', async () => {
		mockSearchParams = new URLSearchParams({ verein_id: '7', empfaengerrolle: 'sportleiter' });
		(nachrichtenApi.vereinEmpfaenger as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 99, username: 'preset_user' }
		]);
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(nachrichtenApi.vereinEmpfaenger).toHaveBeenCalledWith('token', 7, 'sportleiter');
		expect(screen.getByText('preset_user')).toBeInTheDocument();
	});

	it('zeigt Hinweis und deaktiviert Senden bei leerem Preset-Ergebnis', async () => {
		mockSearchParams = new URLSearchParams({ verein_id: '7', empfaengerrolle: 'ausrichter' });
		(nachrichtenApi.vereinEmpfaenger as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		expect(screen.getByText(/keine passenden empfänger/i)).toBeInTheDocument();
		expect(screen.getByRole('button', { name: /senden/i })).toBeDisabled();
	});

	it('wechselt in den Broadcast-Modus mit vorausgewählter Veranstaltung bei modus=broadcast', async () => {
		mockSearchParams = new URLSearchParams({ modus: 'broadcast', veranstaltung_id: '10' });
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		const select = screen.getByLabelText(/veranstaltung/i) as HTMLSelectElement;
		expect(select.value).toBe('10');
	});

	it('zeigt den Broadcast-Umschalter auch für Admins (Regression-Fix)', async () => {
		mockAuth.user = {
			id: 1,
			is_staff: true,
			username: 'admin',
			email: 'a@b.de',
			groups: [],
			permissions: []
		};
		mockAuth.hasPermission.mockReturnValue(false);
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText(/broadcast an veranstaltung/i)).toBeInTheDocument();
	});

	it('sendet empfaenger_ids beim Absenden im Mehrfachempfänger-Modus', async () => {
		const user = userEvent.setup();
		(nachrichtenApi.create as ReturnType<typeof vi.fn>).mockResolvedValue({ id: 1 });
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.selectOptions(screen.getByLabelText(/empfänger/i), '3');
		await user.type(screen.getByLabelText(/betreff/i), 'Info');

		const editor = document.querySelector('.ProseMirror') as HTMLElement;
		editor.focus();
		await user.type(editor, 'Hallo alle');

		await user.click(screen.getByRole('button', { name: /senden/i }));

		await waitFor(() =>
			expect(nachrichtenApi.create).toHaveBeenCalledWith('token', {
				recipient_ids: [3],
				subject: 'Info',
				text: '<p>Hallo alle</p>'
			})
		);
	});
});
