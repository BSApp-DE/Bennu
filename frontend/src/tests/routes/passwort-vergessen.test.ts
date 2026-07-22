import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import PasswortVergessenPage from '../../routes/passwort-vergessen/+page.svelte';

const mockAuthApi = vi.hoisted(() => ({
	requestPasswordReset: vi.fn()
}));

vi.mock('$lib/api/auth', () => ({ authApi: mockAuthApi }));

describe('Passwort vergessen Page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
	});

	it('zeigt das E-Mail-Formular initial an', () => {
		render(PasswortVergessenPage);
		expect(screen.getByLabelText(/e-mail-adresse/i)).toBeInTheDocument();
		expect(screen.getByRole('button', { name: /link anfordern/i })).toBeInTheDocument();
	});

	it('zeigt die generische Erfolgsmeldung bei erfolgreicher Anfrage', async () => {
		mockAuthApi.requestPasswordReset.mockResolvedValue(undefined);
		const user = userEvent.setup();
		render(PasswortVergessenPage);

		await user.type(screen.getByLabelText(/e-mail-adresse/i), 'bekannt@example.de');
		await user.click(screen.getByRole('button', { name: /link anfordern/i }));

		await waitFor(() =>
			expect(
				screen.getByText(/falls ein konto mit dieser e-mail-adresse existiert/i)
			).toBeInTheDocument()
		);
		expect(mockAuthApi.requestPasswordReset).toHaveBeenCalledWith('bekannt@example.de');
	});

	// Issue #121 — Enumeration-Schutz: Selbst bei einem Backend-Fehler (z.B. Rate-Limit, Netzwerk)
	// darf die UI niemals einen abweichenden Zustand zeigen, sonst wäre eine Unterscheidung
	// zwischen "E-Mail existiert" und "Fehler" von außen beobachtbar.
	it('zeigt dieselbe generische Erfolgsmeldung auch bei einem Backend-Fehler', async () => {
		mockAuthApi.requestPasswordReset.mockRejectedValue(new Error('network error'));
		const user = userEvent.setup();
		render(PasswortVergessenPage);

		await user.type(screen.getByLabelText(/e-mail-adresse/i), 'unbekannt@example.de');
		await user.click(screen.getByRole('button', { name: /link anfordern/i }));

		await waitFor(() =>
			expect(
				screen.getByText(/falls ein konto mit dieser e-mail-adresse existiert/i)
			).toBeInTheDocument()
		);
	});
});
