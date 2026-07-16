import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import NachrichtenPage from '../../routes/nachrichten/+page.svelte';
import { goto } from '$app/navigation';
import type { Nachricht } from '$lib/api/nachrichten';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	isAuthenticated: true,
	accessToken: 'token',
	user: { id: 1, is_staff: false, username: 'u', email: 'u@b.de', groups: [], permissions: [] }
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/nachrichten', () => ({
	nachrichtenApi: { list: vi.fn() }
}));

import { nachrichtenApi } from '$lib/api/nachrichten';

const mockNachrichten: Nachricht[] = [
	{
		id: 1,
		sender_id: 2,
		sender_username: 'ligaleiter',
		empfaenger_id: 1,
		empfaenger_username: 'u',
		betreff: 'Ungelesen von Ligaleiter',
		text: 'Hallo',
		parent_id: null,
		broadcast_gruppe: null,
		gelesen_am: null,
		erstellt_am: '2026-01-02T00:00:00Z'
	},
	{
		id: 2,
		sender_id: 1,
		sender_username: 'u',
		empfaenger_id: 3,
		empfaenger_username: 'sportleiter',
		betreff: 'Von mir gesendet',
		text: 'Antwort',
		parent_id: null,
		broadcast_gruppe: null,
		gelesen_am: null,
		erstellt_am: '2026-01-01T00:00:00Z'
	}
];

describe('Nachrichten Posteingang', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(nachrichtenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue(mockNachrichten);
	});

	it('shows loading spinner initially', () => {
		render(NachrichtenPage);
		expect(screen.getByRole('status')).toBeInTheDocument();
	});

	it('lists gesendete und empfangene nachrichten', async () => {
		render(NachrichtenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText('Ungelesen von Ligaleiter')).toBeInTheDocument();
		expect(screen.getByText('Von mir gesendet')).toBeInTheDocument();
	});

	it('shows empty state when inbox has no messages', async () => {
		(nachrichtenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		render(NachrichtenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText(/noch keine Nachrichten/i)).toBeInTheDocument();
	});

	it('navigates to detail page on row click', async () => {
		const user = userEvent.setup();
		render(NachrichtenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		await user.click(screen.getByText('Ungelesen von Ligaleiter'));
		expect(goto).toHaveBeenCalledWith('/nachrichten/1');
	});

	it('redirects to login when not authenticated', async () => {
		mockAuth.isAuthenticated = false;
		render(NachrichtenPage);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/login'));
		mockAuth.isAuthenticated = true;
	});
});
