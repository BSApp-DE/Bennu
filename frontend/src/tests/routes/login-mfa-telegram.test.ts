import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LoginPage from '../../routes/login/+page.svelte';

const mockAuth = vi.hoisted(() => ({ loading: false, login: vi.fn(), completeMfa: vi.fn() }));
vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/config.svelte', () => ({ appConfig: { allowRegistration: false } }));
vi.mock('$lib/stores/toast.svelte', () => ({ toasts: { error: vi.fn(), success: vi.fn() } }));
const mockAuthApi = vi.hoisted(() => ({ mfaResend: vi.fn() }));
vi.mock('$lib/api/auth', () => ({ authApi: mockAuthApi }));

describe('Login — Login-Code per Telegram (Issue #215)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.login.mockResolvedValue({ mfa_token: 'tok1', method: 'telegram' });
		mockAuthApi.mfaResend.mockResolvedValue(undefined);
	});

	async function toMfaStep() {
		const user = userEvent.setup();
		render(LoginPage);
		await user.type(screen.getByLabelText(/benutzername/i), 'testuser');
		await user.type(screen.getByLabelText(/passwort/i), 'password123');
		await user.click(screen.getByRole('button', { name: /anmelden/i }));
		return user;
	}

	it('zeigt den Telegram-Hinweis', async () => {
		await toMfaStep();
		expect(await screen.findByText(/an dein telegram gesendet/i)).toBeInTheDocument();
	});

	it('Fallback: Code per E-Mail anfordern und Hinweis wechselt auf E-Mail', async () => {
		const user = await toMfaStep();
		await user.click(await screen.findByRole('button', { name: /code per e-mail senden/i }));
		await waitFor(() => expect(mockAuthApi.mfaResend).toHaveBeenCalledWith('tok1', 'MAIL'));
		expect(await screen.findByText(/an deine e-mail-adresse gesendet/i)).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: /code per e-mail senden/i })).toBeNull();
	});

	it('erneutes Senden bleibt beim Telegram-Kanal', async () => {
		const user = await toMfaStep();
		await user.click(await screen.findByRole('button', { name: /code erneut senden/i }));
		await waitFor(() => expect(mockAuthApi.mfaResend).toHaveBeenCalledWith('tok1'));
	});
});
