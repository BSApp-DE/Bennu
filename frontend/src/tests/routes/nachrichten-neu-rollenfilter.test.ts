import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import NachrichtNeuPage from '../../routes/nachrichten/neu/+page.svelte';
import type { EmpfaengerOption } from '$lib/api/nachrichten';
import type { Veranstaltung } from '$lib/api/wettkampf';

// Issue #144 — Rollenfilter (Ligaleiter/Ausrichter/Sportleiter) für die Mehrfachempfänger-Auswahl.

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	isAuthenticated: true,
	accessToken: 'token',
	user: { id: 1, is_staff: false, username: 'll', email: 'll@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn(() => true)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/stores', () => ({
	page: readable({
		get url() {
			return { searchParams: new URLSearchParams() } as unknown as URL;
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
	{ id: 2, username: 'll_hans', vereine: [], rolle: 'ligaleiter' },
	{ id: 3, username: 'ausrichterA', vereine: ['SV Nord'], rolle: 'ausrichter' },
	{ id: 4, username: 'sportleiterB', vereine: ['SV Süd'], rolle: 'sportleiter' }
];

describe('Neue Nachricht — Rollenfilter (Issue #144)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.hasPermission.mockReturnValue(true);
		(nachrichtenApi.empfaengerOptionen as ReturnType<typeof vi.fn>).mockResolvedValue(mockOptionen);
		(nachrichtenApi.vereinEmpfaenger as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue(
			[] as Veranstaltung[]
		);
	});

	it('zeigt alle 3 Rollenfilter-Buttons wenn mehrere Rollen im Angebot sind', async () => {
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByRole('button', { name: 'Ligaleiter' })).toBeInTheDocument();
		expect(screen.getByRole('button', { name: 'Ausrichter' })).toBeInTheDocument();
		expect(screen.getByRole('button', { name: 'Sportleiter' })).toBeInTheDocument();
	});

	it('filtert die Auswahl-Liste auf die aktivierte Rolle', async () => {
		const user = userEvent.setup();
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.click(screen.getByRole('button', { name: 'Sportleiter' }));

		const select = screen.getByLabelText(/empfänger/i) as HTMLSelectElement;
		const werte = Array.from(select.options).map((o) => o.value);
		expect(werte).toContain('4');
		expect(werte).not.toContain('2');
		expect(werte).not.toContain('3');
	});

	it('verliert bereits hinzugefügte Chips nicht beim Umschalten des Filters', async () => {
		const user = userEvent.setup();
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.selectOptions(screen.getByLabelText(/empfänger/i), '2');
		expect(screen.getByRole('button', { name: /ll_hans entfernen/i })).toBeInTheDocument();

		await user.click(screen.getByRole('button', { name: 'Sportleiter' }));
		expect(screen.getByRole('button', { name: /ll_hans entfernen/i })).toBeInTheDocument();

		await user.click(screen.getByRole('button', { name: 'Sportleiter' }));
		expect(screen.getByRole('button', { name: /ll_hans entfernen/i })).toBeInTheDocument();
	});
});
