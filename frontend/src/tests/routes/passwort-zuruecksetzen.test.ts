import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { readable } from 'svelte/store';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import PasswortZuruecksetzenPage from '../../routes/passwort-zuruecksetzen/[token]/+page.svelte';
import { goto } from '$app/navigation';

vi.mock('$app/stores', () => ({
	page: readable({ params: { token: 'abc123' } }),
	navigating: readable(null),
	updated: readable(false)
}));

const mockAuthApi = vi.hoisted(() => ({
	validateResetToken: vi.fn(),
	resetPassword: vi.fn()
}));
const mockToasts = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }));

vi.mock('$lib/api/auth', () => ({ authApi: mockAuthApi }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: mockToasts,
	toastFromError: vi.fn()
}));

describe('Passwort zurücksetzen Page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
	});

	it('zeigt den ungültig-Zustand bei invalidem Token', async () => {
		mockAuthApi.validateResetToken.mockResolvedValue({ valid: false });
		render(PasswortZuruecksetzenPage);

		await waitFor(() => expect(screen.getByText(/link ungültig/i)).toBeInTheDocument());
		expect(screen.queryByLabelText(/neues passwort/i)).not.toBeInTheDocument();
		expect(mockAuthApi.validateResetToken).toHaveBeenCalledWith('abc123');
	});

	it('zeigt das Formular bei gültigem Token', async () => {
		mockAuthApi.validateResetToken.mockResolvedValue({ valid: true });
		render(PasswortZuruecksetzenPage);

		await waitFor(() => expect(screen.getByLabelText(/^neues passwort$/i)).toBeInTheDocument());
	});

	it('zeigt Fehlermeldung bei nicht übereinstimmenden Passwörtern und sendet nicht ab', async () => {
		mockAuthApi.validateResetToken.mockResolvedValue({ valid: true });
		const user = userEvent.setup();
		render(PasswortZuruecksetzenPage);

		await waitFor(() => expect(screen.getByLabelText(/^neues passwort$/i)).toBeInTheDocument());
		await user.type(screen.getByLabelText(/^neues passwort$/i), 'Sicher123!');
		await user.type(screen.getByLabelText(/passwort wiederholen/i), 'Anders123!');
		await user.click(screen.getByRole('button', { name: /passwort setzen/i }));

		await waitFor(() => expect(screen.getByText(/stimmen nicht überein/i)).toBeInTheDocument());
		expect(mockAuthApi.resetPassword).not.toHaveBeenCalled();
	});

	it('setzt das Passwort und leitet bei Erfolg zu /login weiter', async () => {
		mockAuthApi.validateResetToken.mockResolvedValue({ valid: true });
		mockAuthApi.resetPassword.mockResolvedValue(undefined);
		const user = userEvent.setup();
		render(PasswortZuruecksetzenPage);

		await waitFor(() => expect(screen.getByLabelText(/^neues passwort$/i)).toBeInTheDocument());
		await user.type(screen.getByLabelText(/^neues passwort$/i), 'Sicher123!');
		await user.type(screen.getByLabelText(/passwort wiederholen/i), 'Sicher123!');
		await user.click(screen.getByRole('button', { name: /passwort setzen/i }));

		await waitFor(() =>
			expect(mockAuthApi.resetPassword).toHaveBeenCalledWith('abc123', 'Sicher123!', 'Sicher123!')
		);
		expect(mockToasts.success).toHaveBeenCalled();
		expect(goto).toHaveBeenCalledWith('/login');
	});
});
