/**
 * Tests für die TOTP-Sektion auf der Profilseite:
 * - Status anzeigen (aktiv / inaktiv)
 * - Setup-Flow: QR-Code anzeigen, Code bestätigen
 * - Deaktivieren
 */
import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ProfilePage from '../../routes/profile/+page.svelte';

const mockUser = vi.hoisted(() => ({
	username: 'testuser',
	email: 'test@example.com',
	groups: [],
	permissions: [],
	is_staff: false
}));

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	isAuthenticated: true,
	accessToken: 'tok',
	user: mockUser
}));
vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));

const mockAuthApi = vi.hoisted(() => ({
	totpStatus: vi.fn(),
	totpSetup: vi.fn(),
	totpConfirm: vi.fn(),
	totpDelete: vi.fn()
}));
vi.mock('$lib/api/auth', () => ({ authApi: mockAuthApi }));

vi.mock('$lib/api/profile', () => ({
	profileApi: {
		update: vi.fn().mockResolvedValue(mockUser),
		changePassword: vi.fn().mockResolvedValue(undefined)
	}
}));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { error: vi.fn(), success: vi.fn() },
	toastFromError: vi.fn()
}));

const TOTP_SETUP_RESULT = {
	secret: 'JBSWY3DPEHPK3PXP',
	provisioning_uri: 'otpauth://totp/BSApp-Liga:test@example.com?secret=JBSWY3DPEHPK3PXP',
	qr_b64: 'data:image/png;base64,abc123'
};

describe('Profilseite — TOTP Sektion', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.user = { ...mockUser };
	});

	it('zeigt "Nicht eingerichtet" wenn TOTP inaktiv', async () => {
		mockAuthApi.totpStatus.mockResolvedValue({ is_active: false });
		render(ProfilePage);
		await waitFor(() => {
			expect(screen.getByText('Nicht eingerichtet')).toBeInTheDocument();
		});
	});

	it('zeigt "Aktiv"-Badge wenn TOTP aktiv', async () => {
		mockAuthApi.totpStatus.mockResolvedValue({ is_active: true });
		render(ProfilePage);
		await waitFor(() => {
			expect(screen.getByText('Aktiv')).toBeInTheDocument();
		});
	});

	it('zeigt Setup-Button wenn TOTP inaktiv', async () => {
		mockAuthApi.totpStatus.mockResolvedValue({ is_active: false });
		render(ProfilePage);
		await waitFor(() => {
			expect(screen.getByRole('button', { name: /totp einrichten/i })).toBeInTheDocument();
		});
	});

	it('zeigt Deaktivieren-Button wenn TOTP aktiv', async () => {
		mockAuthApi.totpStatus.mockResolvedValue({ is_active: true });
		render(ProfilePage);
		await waitFor(() => {
			expect(screen.getByRole('button', { name: /deaktivieren/i })).toBeInTheDocument();
		});
	});

	it('ruft totpSetup auf und zeigt QR-Code', async () => {
		const user = userEvent.setup();
		mockAuthApi.totpStatus.mockResolvedValue({ is_active: false });
		mockAuthApi.totpSetup.mockResolvedValue(TOTP_SETUP_RESULT);
		render(ProfilePage);
		await waitFor(() => screen.getByRole('button', { name: /totp einrichten/i }));
		await user.click(screen.getByRole('button', { name: /totp einrichten/i }));
		await waitFor(() => {
			expect(mockAuthApi.totpSetup).toHaveBeenCalledWith('tok');
			expect(screen.getByRole('img', { name: /qr/i })).toBeInTheDocument();
			expect(screen.getByText('JBSWY3DPEHPK3PXP')).toBeInTheDocument();
		});
	});

	it('bestätigt TOTP mit Code und zeigt Aktiv-Badge', async () => {
		const user = userEvent.setup();
		mockAuthApi.totpStatus.mockResolvedValue({ is_active: false });
		mockAuthApi.totpSetup.mockResolvedValue(TOTP_SETUP_RESULT);
		mockAuthApi.totpConfirm.mockResolvedValue(undefined);
		render(ProfilePage);
		await waitFor(() => screen.getByRole('button', { name: /totp einrichten/i }));
		await user.click(screen.getByRole('button', { name: /totp einrichten/i }));
		await waitFor(() => screen.getByLabelText(/code aus der app/i));
		await user.type(screen.getByLabelText(/code aus der app/i), '123456');
		await user.click(screen.getByRole('button', { name: /aktivieren/i }));
		await waitFor(() => {
			expect(mockAuthApi.totpConfirm).toHaveBeenCalledWith('tok', '123456');
			expect(screen.getByText('Aktiv')).toBeInTheDocument();
		});
	});

	it('zeigt Fehlermeldung bei falschem Bestätigungs-Code', async () => {
		const user = userEvent.setup();
		const { APIError } = await import('$lib/api/client');
		mockAuthApi.totpStatus.mockResolvedValue({ is_active: false });
		mockAuthApi.totpSetup.mockResolvedValue(TOTP_SETUP_RESULT);
		mockAuthApi.totpConfirm.mockRejectedValue(new APIError(400, { detail: 'Ungültig' }));
		const mockToasts = await import('$lib/stores/toast.svelte');
		render(ProfilePage);
		await waitFor(() => screen.getByRole('button', { name: /totp einrichten/i }));
		await user.click(screen.getByRole('button', { name: /totp einrichten/i }));
		await waitFor(() => screen.getByLabelText(/code aus der app/i));
		await user.type(screen.getByLabelText(/code aus der app/i), '000000');
		await user.click(screen.getByRole('button', { name: /aktivieren/i }));
		await waitFor(() => {
			expect(mockToasts.toasts.error).toHaveBeenCalled();
		});
	});

	it('deaktiviert TOTP nach Passwort-Bestätigung', async () => {
		// Issue #30 — Deaktivieren verlangt jetzt current_password statt einem reinen
		// Bestätigungs-Modal (verhindert MFA-Entfernung mit nur einem gestohlenen Access-Token).
		const user = userEvent.setup();
		mockAuthApi.totpStatus.mockResolvedValue({ is_active: true });
		mockAuthApi.totpDelete.mockResolvedValue(undefined);
		render(ProfilePage);
		await waitFor(() => screen.getByRole('button', { name: /deaktivieren/i }));
		await user.click(screen.getByRole('button', { name: /deaktivieren/i }));
		// Inline-Passwortfeld erscheint statt Modal — Label "Aktuelles Passwort" existiert auch
		// im (immer sichtbaren) Passwort-ändern-Formular, daher gezielt über die ID auswählen.
		await waitFor(() => document.getElementById('totp-deactivate-password'));
		await user.type(document.getElementById('totp-deactivate-password')!, 'Testpass123!');
		await user.click(screen.getByRole('button', { name: /deaktivieren/i }));
		await waitFor(() => {
			expect(mockAuthApi.totpDelete).toHaveBeenCalledWith('tok', 'Testpass123!');
			expect(screen.getByText('Nicht eingerichtet')).toBeInTheDocument();
		});
	});

	it('Deaktivieren-Button bleibt ohne Passwort deaktiviert', async () => {
		const user = userEvent.setup();
		mockAuthApi.totpStatus.mockResolvedValue({ is_active: true });
		render(ProfilePage);
		await waitFor(() => screen.getByRole('button', { name: /deaktivieren/i }));
		await user.click(screen.getByRole('button', { name: /deaktivieren/i }));
		await waitFor(() => document.getElementById('totp-deactivate-password'));
		expect(screen.getByRole('button', { name: /deaktivieren/i })).toBeDisabled();
		expect(mockAuthApi.totpDelete).not.toHaveBeenCalled();
	});
});
