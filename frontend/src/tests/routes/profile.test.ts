import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ProfilePage from '../../routes/profile/+page.svelte';

const mockUser = vi.hoisted(() => ({
	username: 'testuser',
	email: 'test@example.com',
	groups: ['Ligaleiter'],
	permissions: [],
	is_staff: false
}));

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	isAuthenticated: true,
	accessToken: 'token123',
	user: mockUser
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/api/profile', () => ({
	profileApi: {
		update: vi.fn().mockResolvedValue({ ...mockUser }),
		changePassword: vi.fn().mockResolvedValue(undefined)
	}
}));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { error: vi.fn(), success: vi.fn() },
	toastFromError: vi.fn()
}));

import { profileApi } from '$lib/api/profile';

describe('Profile Page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.initialized = true;
		mockAuth.isAuthenticated = true;
		mockAuth.user = { ...mockUser };
		(profileApi.update as ReturnType<typeof vi.fn>).mockResolvedValue({ ...mockUser });
		(profileApi.changePassword as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
	});

	it('renders username', () => {
		render(ProfilePage);
		expect(screen.getByText('testuser')).toBeInTheDocument();
	});

	it('renders user groups as badges', () => {
		render(ProfilePage);
		expect(screen.getByText('Ligaleiter')).toBeInTheDocument();
	});

	it('renders email input pre-filled', () => {
		render(ProfilePage);
		const emailInput = screen.getByLabelText(/e-mail/i);
		expect(emailInput).toHaveValue('test@example.com');
	});

	it('renders password change form fields', () => {
		render(ProfilePage);
		expect(screen.getByLabelText('Aktuelles Passwort')).toBeInTheDocument();
		expect(screen.getByLabelText('Neues Passwort')).toBeInTheDocument();
		expect(screen.getByLabelText('Neues Passwort bestätigen')).toBeInTheDocument();
	});

	it('calls profileApi.update on email save', async () => {
		const user = userEvent.setup();
		render(ProfilePage);
		const saveButtons = screen.getAllByRole('button');
		await user.click(saveButtons[0]);
		expect(profileApi.update).toHaveBeenCalled();
	});

	it('shows "Keine Rollen zugewiesen" when user has no groups', () => {
		mockAuth.user = { ...mockUser, groups: [] };
		render(ProfilePage);
		expect(screen.getByText('Keine Rollen zugewiesen')).toBeInTheDocument();
	});
});
