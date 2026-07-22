import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import NachrichtNeuPage from '../../routes/nachrichten/neu/+page.svelte';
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

// Issue #144 — Verein/Ligaleiter-Kennzeichnung der Empfänger-Optionen.
const mockOptionen: EmpfaengerOption[] = [
	{ id: 2, username: 'ligaleiter', vereine: [], rolle: 'ligaleiter' },
	{ id: 3, username: 'sportleiter', vereine: ['SV Musterstadt'], rolle: 'sportleiter' }
];
const mockVeranstaltungen: Veranstaltung[] = [];

describe('Neue Nachricht — Verein-/Ligaleiter-Anzeige (Issue #144)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.hasPermission.mockReturnValue(false);
		(nachrichtenApi.empfaengerOptionen as ReturnType<typeof vi.fn>).mockResolvedValue(mockOptionen);
		(wettkampfApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue(
			mockVeranstaltungen
		);
	});

	it('zeigt Ligaleiter-Option mit Rollenlabel statt Verein', async () => {
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByRole('option', { name: 'ligaleiter (Ligaleiter)' })).toBeInTheDocument();
	});

	it('zeigt Sportleiter-Option mit Verein in Klammern', async () => {
		render(NachrichtNeuPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(
			screen.getByRole('option', { name: 'sportleiter (SV Musterstadt)' })
		).toBeInTheDocument();
	});
});
