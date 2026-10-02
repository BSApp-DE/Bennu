import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import BenutzerPage from '../../routes/verwaltung/benutzer/+page.svelte';
import { reactiveAuthMock } from '../mocks/authReactive.svelte';

// Tests für Issue #78: Einstiege in die Änderungshistorie auf /verwaltung/benutzer.

vi.mock('$lib/stores/auth.svelte', async () => {
	const { reactiveAuthMock } = await import('../mocks/authReactive.svelte');
	return { auth: reactiveAuthMock };
});
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$lib/api/admin', () => ({
	adminApi: {
		listUsers: vi.fn(),
		listRoles: vi.fn(),
		listPermissions: vi.fn(() => Promise.resolve([])),
		getBenutzerHistorie: vi.fn()
	}
}));

import { adminApi } from '$lib/api/admin';

const USER = {
	id: 7,
	username: 'maxm',
	email: 'm@x.de',
	is_staff: false,
	is_active: true,
	groups: ['Sportleiter'],
	totp_active: false
};

function setUser(isStaff: boolean) {
	reactiveAuthMock.initialized = true;
	reactiveAuthMock.accessToken = 'token';
	reactiveAuthMock.hasPermission = vi.fn(() => true);
	reactiveAuthMock.user = {
		id: 1,
		is_staff: isStaff,
		username: 'admin',
		email: 'a@b.de',
		groups: [],
		permissions: []
	};
}

describe('Benutzerverwaltung — Änderungshistorie-Buttons (Issue #78)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		setUser(true);
		(adminApi.listUsers as ReturnType<typeof vi.fn>).mockResolvedValue([USER]);
		(adminApi.listRoles as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(adminApi.getBenutzerHistorie as ReturnType<typeof vi.fn>).mockResolvedValue({
			items: [],
			total: 0
		});
	});

	it('„Änderungshistorie" öffnet das Modal ohne Benutzerfilter', async () => {
		render(BenutzerPage);
		await screen.findByText('maxm');
		await fireEvent.click(screen.getByRole('button', { name: /Änderungshistorie/ }));
		await waitFor(() => expect(adminApi.getBenutzerHistorie).toHaveBeenCalled());
		const params = (adminApi.getBenutzerHistorie as ReturnType<typeof vi.fn>).mock.calls[0][1];
		expect(params.benutzer_id).toBeUndefined();
		expect(await screen.findByPlaceholderText(/Benutzername suchen/)).toBeInTheDocument();
	});

	it('„Historie" in der Zeile öffnet das Modal vorgefiltert auf den Benutzer', async () => {
		render(BenutzerPage);
		await screen.findByText('maxm');
		await fireEvent.click(document.getElementById('historie-user-7')!);
		await waitFor(() =>
			expect(adminApi.getBenutzerHistorie).toHaveBeenCalledWith(
				'token',
				expect.objectContaining({ benutzer_id: 7 })
			)
		);
		expect(await screen.findByText('Historie: maxm')).toBeInTheDocument();
	});

	it('Nicht-Staff sieht keine Historie-Buttons', async () => {
		setUser(false);
		render(BenutzerPage);
		await screen.findByText('maxm');
		expect(screen.queryByRole('button', { name: /Änderungshistorie/ })).not.toBeInTheDocument();
		expect(document.getElementById('historie-user-7')).toBeNull();
	});
});
