import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ProfilePage from '../../routes/profile/+page.svelte';

const mockUser = vi.hoisted(() => ({
	username: 'testuser',
	email: 'test@example.com',
	groups: [] as string[],
	permissions: [] as string[],
	is_staff: false,
	benachrichtigungsintervall: 'SOFORT' as const,
	nur_neue_nachrichten: false
}));

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	isAuthenticated: true,
	accessToken: 'token123',
	user: mockUser
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/api/auth', async () => {
	const actual = await vi.importActual('$lib/api/auth');
	return {
		...actual,
		authApi: {
			totpStatus: vi.fn().mockResolvedValue({ is_active: false })
		}
	};
});
vi.mock('$lib/api/profile', () => ({
	profileApi: {
		update: vi.fn(),
		changePassword: vi.fn()
	}
}));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { error: vi.fn(), success: vi.fn() },
	toastFromError: vi.fn()
}));

import { profileApi } from '$lib/api/profile';

describe('Profile — Nur neue Nachrichten melden (Issue #37)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.user = { ...mockUser };
		(profileApi.update as ReturnType<typeof vi.fn>).mockResolvedValue({
			...mockUser,
			nur_neue_nachrichten: true
		});
	});

	it('zeigt den aktuellen Wert (Default: unchecked) korrekt an', () => {
		render(ProfilePage);
		const checkbox = screen.getByLabelText(/nur neue nachrichten melden/i) as HTMLInputElement;
		expect(checkbox.checked).toBe(false);
	});

	it('speichert den Toggle unabhängig vom Intervall-Feld', async () => {
		const user = userEvent.setup();
		render(ProfilePage);
		const block = screen.getByTestId('nur-neue-nachrichten-block');
		const checkbox = within(block).getByLabelText(/nur neue nachrichten melden/i);
		await user.click(checkbox);
		await user.click(within(block).getByRole('button', { name: /speichern/i }));

		await waitFor(() =>
			expect(profileApi.update).toHaveBeenCalledWith('token123', {
				nur_neue_nachrichten: true
			})
		);
	});
});
