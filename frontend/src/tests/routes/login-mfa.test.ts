/**
 * Tests für den MFA-Schritt auf der Login-Seite:
 * - Mail-OTP: Hinweisbox + Code-Eingabe + Resend
 * - TOTP: Hinweisbox + Code-Eingabe
 * - Fehlerbehandlung bei falschem Code
 * - Zurück-Link zum Anmeldeschritt
 */
import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LoginPage from '../../routes/login/+page.svelte';
import { goto } from '$app/navigation';

// auth.login gibt bei MFA ein Objekt zurück, bei Erfolg null
const mockAuth = vi.hoisted(() => ({
	loading: false,
	login: vi.fn(),
	completeMfa: vi.fn()
}));
vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/config.svelte', () => ({ appConfig: { allowRegistration: false } }));

const mockToasts = vi.hoisted(() => ({ error: vi.fn(), success: vi.fn() }));
vi.mock('$lib/stores/toast.svelte', () => ({ toasts: mockToasts }));

const mockAuthApi = vi.hoisted(() => ({ mfaResend: vi.fn() }));
vi.mock('$lib/api/auth', () => ({ authApi: mockAuthApi }));

async function enterCredentialsAndSubmit() {
	const user = userEvent.setup();
	render(LoginPage);
	await user.type(screen.getByLabelText(/benutzername/i), 'testuser');
	await user.type(screen.getByLabelText(/passwort/i), 'password123');
	await user.click(screen.getByRole('button', { name: /anmelden/i }));
}

describe('Login Page — MFA Mail-OTP Schritt', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.loading = false;
		mockAuth.login.mockResolvedValue({ mfa_token: 'tok123', method: 'mail' });
		mockAuth.completeMfa.mockResolvedValue(undefined);
		mockAuthApi.mfaResend.mockResolvedValue(undefined);
	});

	it('zeigt Mail-OTP-Hinweis nach Login', async () => {
		await enterCredentialsAndSubmit();
		await waitFor(() => {
			expect(screen.getByText(/zwei-faktor/i)).toBeInTheDocument();
			expect(screen.getByText(/e-mail/i)).toBeInTheDocument();
		});
		// Kein Redirect nach Schritt 1
		expect(goto).not.toHaveBeenCalled();
	});

	it('zeigt Code-Eingabefeld im MFA-Schritt', async () => {
		await enterCredentialsAndSubmit();
		await waitFor(() => {
			expect(screen.getByLabelText(/einmal-code/i)).toBeInTheDocument();
		});
	});

	it('ruft completeMfa mit Code auf und leitet weiter', async () => {
		const user = userEvent.setup();
		await enterCredentialsAndSubmit();
		await waitFor(() => screen.getByLabelText(/einmal-code/i));
		await user.type(screen.getByLabelText(/einmal-code/i), '123456');
		await user.click(screen.getByRole('button', { name: /code bestätigen/i }));
		await waitFor(() => {
			expect(mockAuth.completeMfa).toHaveBeenCalledWith('tok123', '123456');
			expect(goto).toHaveBeenCalledWith('/');
		});
	});

	it('zeigt Fehlermeldung bei falschem Code', async () => {
		const user = userEvent.setup();
		const { APIError } = await import('$lib/api/client');
		mockAuth.completeMfa.mockRejectedValue(new APIError(401, { detail: 'Ungültig' }));
		await enterCredentialsAndSubmit();
		await waitFor(() => screen.getByLabelText(/einmal-code/i));
		await user.type(screen.getByLabelText(/einmal-code/i), '000000');
		await user.click(screen.getByRole('button', { name: /code bestätigen/i }));
		await waitFor(() => {
			expect(mockToasts.error).toHaveBeenCalled();
		});
	});

	it('zeigt Resend-Button für Mail-OTP', async () => {
		await enterCredentialsAndSubmit();
		await waitFor(() => {
			expect(screen.getByRole('button', { name: /erneut/i })).toBeInTheDocument();
		});
	});

	it('sendet Code erneut auf Resend-Klick', async () => {
		const user = userEvent.setup();
		await enterCredentialsAndSubmit();
		await waitFor(() => screen.getByRole('button', { name: /erneut/i }));
		await user.click(screen.getByRole('button', { name: /erneut/i }));
		await waitFor(() => {
			expect(mockAuthApi.mfaResend).toHaveBeenCalledWith('tok123');
			expect(mockToasts.success).toHaveBeenCalled();
		});
	});

	it('kehrt zum Login zurück über Zurück-Link', async () => {
		const user = userEvent.setup();
		await enterCredentialsAndSubmit();
		await waitFor(() => screen.getByRole('button', { name: /zurück/i }));
		await user.click(screen.getByRole('button', { name: /zurück/i }));
		await waitFor(() => {
			expect(screen.getByLabelText(/benutzername/i)).toBeInTheDocument();
		});
	});
});

describe('Login Page — MFA TOTP Schritt', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.loading = false;
		mockAuth.login.mockResolvedValue({ mfa_token: 'totptok', method: 'totp' });
		mockAuth.completeMfa.mockResolvedValue(undefined);
	});

	it('zeigt TOTP-Hinweis nach Login', async () => {
		await enterCredentialsAndSubmit();
		await waitFor(() => {
			expect(screen.getByText(/authenticator/i)).toBeInTheDocument();
		});
	});

	it('zeigt keinen Resend-Button für TOTP', async () => {
		await enterCredentialsAndSubmit();
		await waitFor(() => screen.getByLabelText(/einmal-code/i));
		expect(screen.queryByRole('button', { name: /erneut/i })).not.toBeInTheDocument();
	});
});
