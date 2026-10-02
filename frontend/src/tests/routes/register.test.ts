import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import RegisterPage from '../../routes/register/+page.svelte';

const mockAuth = vi.hoisted(() => ({ loading: false, register: vi.fn() }));
const mockAppConfig = vi.hoisted(() => ({ allowRegistration: true, loaded: true }));
const mockToasts = vi.hoisted(() => ({ error: vi.fn(), success: vi.fn() }));
const CAPTCHA_SOLUTION = vi.hoisted(() => ({
	salt: 'abc',
	difficulty: 8,
	issued_at: 1,
	expires_at: 2,
	signature: 'sig',
	nonce: '42'
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/config.svelte', () => ({ appConfig: mockAppConfig }));
vi.mock('$lib/stores/toast.svelte', () => ({ toasts: mockToasts, toastFromError: vi.fn() }));
// Issue #86 — die Seite startet beim Öffnen die Captcha-Aufgabe; hier mit fester Lösung ersetzt.
vi.mock('$lib/captcha', () => ({
	CaptchaUnsupportedError: class extends Error {},
	startCaptcha: () => ({
		solution: () => Promise.resolve(CAPTCHA_SOLUTION),
		refresh: () => {},
		dispose: () => {}
	})
}));
// Issue #80 — das Formular lädt die untersten Regionen für die Region-Auswahl.
vi.mock('$lib/api/public', () => ({
	publicApi: {
		listRegionen: vi.fn(() => Promise.resolve([])),
		getUntersteRegionen: vi.fn(() =>
			Promise.resolve([
				{
					id: 7,
					name: 'Stuttgart',
					kuerzel: 'ST',
					parent_id: 1,
					logo_url: null,
					kuerzel_volles: 'DWTST'
				}
			])
		)
	}
}));

// Issue #80 — zusätzliche Pflichtfelder (Verein anlegen) vor dem Absenden ausfüllen.
async function fillVerein(user: ReturnType<typeof userEvent.setup>) {
	await user.type(screen.getByLabelText(/vereinsname/i), 'TV Neu');
	await screen.findByRole('option', { name: 'Stuttgart' });
	await user.selectOptions(screen.getByLabelText(/^region$/i), '7');
	await user.type(screen.getByLabelText(/vereinsnummer/i), '001');
}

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
		expect(screen.getByLabelText(/vereinsname/i)).toBeInTheDocument();
		expect(screen.getByLabelText(/^region$/i)).toBeInTheDocument();
		expect(screen.getByLabelText(/vereinsnummer/i)).toBeInTheDocument();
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
		await fillVerein(user);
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
		await fillVerein(user);
		await user.click(screen.getByRole('button'));

		expect(mockAuth.register).toHaveBeenCalledWith(
			'newuser',
			'a@b.de',
			'secret123',
			'secret123',
			'TV Neu',
			'001',
			7,
			CAPTCHA_SOLUTION,
			''
		);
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
