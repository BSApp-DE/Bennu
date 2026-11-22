import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import NachrichtNeuPage from '../../routes/nachrichten/neu/+page.svelte';
import { goto } from '$app/navigation';
import { APIError } from '$lib/api/client';
import type { EmpfaengerOption } from '$lib/api/nachrichten';
import type { Veranstaltung } from '$lib/api/wettkampf';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	isAuthenticated: true,
	accessToken: 'token',
	user: { id: 1, is_staff: false, username: 'u', email: 'u@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn(() => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/nachrichten', () => ({
	nachrichtenApi: {
		empfaengerOptionen: vi.fn(),
		create: vi.fn(),
		broadcast: vi.fn()
	}
}));
vi.mock('$lib/api/wettkampf', () => ({
	wettkampfApi: { listVeranstaltungen: vi.fn() }
}));

import { nachrichtenApi } from '$lib/api/nachrichten';
import { wettkampfApi } from '$lib/api/wettkampf';

// Bewusst mit mind. 2 Optionen pro Select: happy-dom unterstützt :checked für <option>
// nicht, wodurch eine Auswahl der jeweils ERSTEN Option auch bei kaputter
// Select-Bindung "zufällig" korrekt erscheinen würde (siehe Issue #104-Review-Hinweis).
const mockOptionen: EmpfaengerOption[] = [
	{ id: 2, username: 'ligaleiter' },
	{ id: 3, username: 'ausrichter' }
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
	},
	{
		id: 11,
		name: 'Landesliga 2026',
		sport_year: 2026,
		league_id: 6,
		league_name: 'Landesliga',
		league_managers: [{ id: 1, email: 'll@test.de' }],
		registration_deadline: '2026-06-01',
		size: 6,
		phase: 1,
		has_custom_schedule: false
	}
];

describe('Neue Nachricht / Broadcast', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.hasPermission.mockReturnValue(false);
		(nachrichtenApi.empfaengerOptionen as ReturnType<typeof vi.fn>).mockResolvedValue(mockOptionen);
		(wettkampfApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue(
			mockVeranstaltungen
		);
	});

	it('zeigt nur die vom Backend gelieferten Empfänger + die Admin-Sonderoption', async () => {
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByRole('option', { name: 'ligaleiter' })).toBeInTheDocument();
		expect(screen.getByRole('option', { name: 'ausrichter' })).toBeInTheDocument();
		expect(screen.getByRole('option', { name: /admins/i })).toBeInTheDocument();
	});

	it('zeigt die Broadcast-Option nicht für Nicht-Ligaleiter', async () => {
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.queryByText(/broadcast an veranstaltung/i)).not.toBeInTheDocument();
	});

	it('zeigt die Broadcast-Option für Ligaleiter', async () => {
		mockAuth.hasPermission.mockReturnValue(true);
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText(/broadcast an veranstaltung/i)).toBeInTheDocument();
	});

	it('sendet eine Broadcast-Nachricht an die gewählte Veranstaltung', async () => {
		mockAuth.hasPermission.mockReturnValue(true);
		(nachrichtenApi.broadcast as ReturnType<typeof vi.fn>).mockResolvedValue({
			count: 4,
			broadcast_group: 'abc'
		});
		const user = userEvent.setup();
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.click(screen.getByText(/broadcast an veranstaltung/i));
		// Bewusst die zweite (nicht die erste/vorausgewählte) Option wählen
		await user.selectOptions(screen.getByLabelText(/veranstaltung/i), '11');
		await user.type(screen.getByLabelText(/betreff/i), 'Sitzung');

		const editor = document.querySelector('.ProseMirror') as HTMLElement;
		editor.focus();
		await user.type(editor, 'Einladung');

		await user.click(screen.getByRole('button', { name: /senden/i }));

		await waitFor(() =>
			expect(nachrichtenApi.broadcast).toHaveBeenCalledWith('token', {
				event_id: 11,
				subject: 'Sitzung',
				text: '<p>Einladung</p>'
			})
		);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/nachrichten'));
	});

	it('zeigt eine Fehlermeldung bei 403 vom Backend', async () => {
		(nachrichtenApi.create as ReturnType<typeof vi.fn>).mockRejectedValue(
			new APIError(403, { detail: 'Forbidden' })
		);
		const user = userEvent.setup();
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		// Bewusst die zweite Option wählen
		await user.selectOptions(screen.getByLabelText(/empfänger/i), '3');
		await user.type(screen.getByLabelText(/betreff/i), 'Frage');

		const editor = document.querySelector('.ProseMirror') as HTMLElement;
		editor.focus();
		await user.type(editor, 'Hallo');

		await user.click(screen.getByRole('button', { name: /senden/i }));

		await waitFor(() =>
			expect(screen.getByText(/darfst diesem empfänger keine nachricht/i)).toBeInTheDocument()
		);
		expect(goto).not.toHaveBeenCalledWith('/nachrichten');
	});
});
