import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LoginPage from '../../routes/login/+page.svelte';
import { goto } from '$app/navigation';

const mockAuth = vi.hoisted(() => ({
	loading: false,
	login: vi.fn()
}));
vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/config.svelte', () => ({ appConfig: { allowRegistration: false } }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { error: vi.fn(), success: vi.fn() }
}));

describe('Login Page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.loading = false;
		mockAuth.login.mockResolvedValue(undefined);
	});

	it('renders login form elements', () => {
		render(LoginPage);
		expect(screen.getByLabelText(/benutzername/i)).toBeInTheDocument();
		expect(screen.getByLabelText(/passwort/i)).toBeInTheDocument();
		expect(screen.getByRole('button')).toBeInTheDocument();
	});

	it('submits form and redirects on success', async () => {
		const user = userEvent.setup();
		render(LoginPage);

		await user.type(screen.getByLabelText(/benutzername/i), 'testuser');
		await user.type(screen.getByLabelText(/passwort/i), 'password123');
		await user.click(screen.getByRole('button'));

		expect(mockAuth.login).toHaveBeenCalledWith('testuser', 'password123');
		expect(goto).toHaveBeenCalledWith('/');
	});

	it('does not show registration link when allowRegistration=false', () => {
		render(LoginPage);
		expect(screen.queryByRole('link', { name: /registrieren/i })).not.toBeInTheDocument();
	});

	it('disables submit button when loading', () => {
		mockAuth.loading = true;
		render(LoginPage);
		expect(screen.getByRole('button')).toBeDisabled();
	});
});
