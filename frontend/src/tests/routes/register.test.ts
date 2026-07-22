import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import RegisterPage from '../../routes/register/+page.svelte';

const mockAuth = vi.hoisted(() => ({ loading: false, register: vi.fn() }));
const mockAppConfig = vi.hoisted(() => ({ allowRegistration: true, loaded: true }));
const mockToasts = vi.hoisted(() => ({ error: vi.fn(), success: vi.fn() }));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/config.svelte', () => ({ appConfig: mockAppConfig }));
vi.mock('$lib/stores/toast.svelte', () => ({ toasts: mockToasts, toastFromError: vi.fn() }));

describe('Register Page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.loading = false;
		mockAuth.register.mockResolvedValue(undefined);
		mockAppConfig.allowRegistration = true;
		mockAppConfig.loaded = true;
	});

	it('renders all registration form fields', () => {
		render(RegisterPage);
		expect(screen.getByLabelText(/benutzername/i)).toBeInTheDocument();
		expect(screen.getByLabelText(/e-mail/i)).toBeInTheDocument();
		expect(screen.getByLabelText(/^passwort$/i)).toBeInTheDocument();
		expect(screen.getByLabelText(/passwort bestätigen/i)).toBeInTheDocument();
	});

	it('shows error toast when passwords do not match', async () => {
		const user = userEvent.setup();
		render(RegisterPage);

		await user.type(screen.getByLabelText(/benutzername/i), 'newuser');
		await user.type(screen.getByLabelText(/e-mail/i), 'a@b.de');
		await user.type(screen.getByLabelText(/^passwort$/i), 'pass1');
		await user.type(screen.getByLabelText(/passwort bestätigen/i), 'pass2');
		await user.click(screen.getByRole('button'));

		expect(mockToasts.error).toHaveBeenCalled();
		expect(mockAuth.register).not.toHaveBeenCalled();
	});

	it('calls auth.register with correct params on matching passwords', async () => {
		const user = userEvent.setup();
		render(RegisterPage);

		await user.type(screen.getByLabelText(/benutzername/i), 'newuser');
		await user.type(screen.getByLabelText(/e-mail/i), 'a@b.de');
		await user.type(screen.getByLabelText(/^passwort$/i), 'secret123');
		await user.type(screen.getByLabelText(/passwort bestätigen/i), 'secret123');
		await user.click(screen.getByRole('button'));

		expect(mockAuth.register).toHaveBeenCalledWith('newuser', 'a@b.de', 'secret123', 'secret123');
	});

	it('disables submit button when loading', () => {
		mockAuth.loading = true;
		render(RegisterPage);
		expect(screen.getByRole('button')).toBeDisabled();
	});

	it('normalizes username input and shows a hint', async () => {
		const user = userEvent.setup();
		render(RegisterPage);

		const usernameInput = screen.getByLabelText(/benutzername/i) as HTMLInputElement;
		await user.type(usernameInput, 'Max Mustermann');

		expect(usernameInput.value).toBe('max.mustermann');
		expect(
			screen.getByText(/keine großbuchstaben oder leerzeichen im benutzernamen erlaubt/i)
		).toBeInTheDocument();
	});
});
