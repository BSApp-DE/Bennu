import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ProfilePage from '../../routes/profile/+page.svelte';

const mockUser = vi.hoisted(() => ({
	username: 'testuser',
	email: 'test@example.com',
	groups: [] as string[],
	permissions: [] as string[],
	is_staff: false,
	benachrichtigungsintervall: 'SOFORT' as const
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

describe('Profile — Benachrichtigungseinstellung (Issue #104)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.user = { ...mockUser };
		(profileApi.update as ReturnType<typeof vi.fn>).mockResolvedValue({
			...mockUser,
			benachrichtigungsintervall: 'WOECHENTLICH'
		});
	});

	it('zeigt das aktuelle Intervall vorausgewählt', () => {
		render(ProfilePage);
		const select = screen.getByLabelText(/benachrichtigungen/i) as HTMLSelectElement;
		expect(select.value).toBe('SOFORT');
	});

	it('speichert ein geändertes Intervall', async () => {
		const user = userEvent.setup();
		render(ProfilePage);
		const select = screen.getByLabelText(/benachrichtigungen/i);
		await user.selectOptions(select, 'WOECHENTLICH');

		const saveButtons = screen.getAllByRole('button', { name: /speichern/i });
		await user.click(saveButtons[saveButtons.length - 1]);

		await waitFor(() =>
			expect(profileApi.update).toHaveBeenCalledWith('token123', {
				benachrichtigungsintervall: 'WOECHENTLICH'
			})
		);
	});
});
