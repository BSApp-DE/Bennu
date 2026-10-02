import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import RegisterPage from '../../routes/register/+page.svelte';

// Tests für Issue #86: unsichtbares Captcha im Registrierungsformular.

const mockAuth = vi.hoisted(() => ({ loading: false, register: vi.fn() }));
const mockAppConfig = vi.hoisted(() => ({ allowRegistration: true, loaded: true }));
const mockToasts = vi.hoisted(() => ({ error: vi.fn(), success: vi.fn(), fromError: vi.fn() }));
const mockCaptcha = vi.hoisted(() => ({
	solution: vi.fn(),
	refresh: vi.fn(),
	dispose: vi.fn(),
	start: vi.fn()
}));
const SOLUTION = vi.hoisted(() => ({
	salt: 'abc',
	difficulty: 8,
	issued_at: 1,
	expires_at: 2,
	signature: 'sig',
	nonce: '7'
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/config.svelte', () => ({ appConfig: mockAppConfig }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: mockToasts,
	toastFromError: mockToasts.fromError
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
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
vi.mock('$lib/captcha', () => ({
	CaptchaUnsupportedError: class CaptchaUnsupportedError extends Error {},
	startCaptcha: () => {
		mockCaptcha.start();
		return mockCaptcha;
	}
}));

async function fillForm(user: ReturnType<typeof userEvent.setup>) {
	await user.type(screen.getByLabelText(/benutzername/i), 'newuser');
	await user.type(screen.getByLabelText(/e-mail/i), 'a@b.de');
	await user.type(screen.getByLabelText(/^passwort$/i), 'secret123');
	await user.type(screen.getByLabelText(/passwort bestätigen/i), 'secret123');
	await user.type(screen.getByLabelText(/vereinsname/i), 'TV Neu');
	await screen.findByRole('option', { name: 'Stuttgart' });
	await user.selectOptions(screen.getByLabelText(/^region$/i), '7');
	await user.type(screen.getByLabelText(/vereinsnummer/i), '001');
}

describe('Register Page — Captcha (Issue #86)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.loading = false;
		mockAuth.register.mockResolvedValue(undefined);
		mockAppConfig.allowRegistration = true;
		mockAppConfig.loaded = true;
		mockCaptcha.solution.mockResolvedValue(SOLUTION);
	});

	it('startet die Captcha-Aufgabe beim Öffnen genau einmal und beendet sie beim Verlassen', () => {
		const { unmount } = render(RegisterPage);
		expect(mockCaptcha.start).toHaveBeenCalledTimes(1);
		unmount();
		expect(mockCaptcha.dispose).toHaveBeenCalled();
	});

	it('startet keine Aufgabe, wenn die Registrierung deaktiviert ist', () => {
		mockAppConfig.allowRegistration = false;
		render(RegisterPage);
		expect(mockCaptcha.start).not.toHaveBeenCalled();
	});

	it('enthält ein Honeypot-Feld, das für Screenreader versteckt und nicht fokussierbar ist', () => {
		const { container } = render(RegisterPage);
		const input = container.querySelector('input[name="website"]') as HTMLInputElement;
		expect(input).toBeInTheDocument();
		expect(input.type).toBe('text');
		expect(input).toHaveAttribute('tabindex', '-1');
		expect(input).toHaveAttribute('autocomplete', 'off');
		expect(input.closest('[aria-hidden="true"]')).not.toBeNull();
		expect(input.closest('[hidden]')).toBeNull();
		expect(input.closest('.d-none')).toBeNull();
		expect(input.style.display).not.toBe('none');
	});

	it('sendet Lösung und Honeypot-Wert an auth.register', async () => {
		const user = userEvent.setup();
		const { container } = render(RegisterPage);
		await fillForm(user);
		const honeypot = container.querySelector('input[name="website"]') as HTMLInputElement;
		await user.type(honeypot, 'spam');
		await user.click(screen.getByRole('button'));

		await waitFor(() =>
			expect(mockAuth.register).toHaveBeenCalledWith(
				'newuser',
				'a@b.de',
				'secret123',
				'secret123',
				'TV Neu',
				'001',
				7,
				SOLUTION,
				'spam'
			)
		);
	});

	it('wartet auf die Lösung und zeigt „Sicherheitsprüfung läuft…“', async () => {
		let resolve!: (v: typeof SOLUTION) => void;
		mockCaptcha.solution.mockReturnValue(new Promise((r) => (resolve = r)));
		const user = userEvent.setup();
		render(RegisterPage);
		await fillForm(user);
		await user.click(screen.getByRole('button'));

		expect(await screen.findByText(/sicherheitsprüfung läuft/i)).toBeInTheDocument();
		expect(mockAuth.register).not.toHaveBeenCalled();

		resolve(SOLUTION);
		await waitFor(() => expect(mockAuth.register).toHaveBeenCalled());
		expect(screen.queryByText(/sicherheitsprüfung läuft/i)).not.toBeInTheDocument();
	});

	it('holt nach einem fehlgeschlagenen Absenden eine frische Aufgabe', async () => {
		mockAuth.register.mockRejectedValue(new Error('409'));
		const user = userEvent.setup();
		render(RegisterPage);
		await fillForm(user);
		await user.click(screen.getByRole('button'));

		await waitFor(() => expect(mockToasts.fromError).toHaveBeenCalled());
		expect(mockCaptcha.refresh).toHaveBeenCalledTimes(1);
	});

	it('registriert ohne Lösung, wenn das Captcha deaktiviert ist (null)', async () => {
		mockCaptcha.solution.mockResolvedValue(null);
		const user = userEvent.setup();
		render(RegisterPage);
		await fillForm(user);
		await user.click(screen.getByRole('button'));

		await waitFor(() =>
			expect(mockAuth.register).toHaveBeenCalledWith(
				'newuser',
				'a@b.de',
				'secret123',
				'secret123',
				'TV Neu',
				'001',
				7,
				null,
				''
			)
		);
	});

	it('zeigt bei nicht unterstütztem Browser eine verständliche Meldung und registriert nicht', async () => {
		const { CaptchaUnsupportedError } = await import('$lib/captcha');
		mockCaptcha.solution.mockRejectedValue(new CaptchaUnsupportedError());
		const user = userEvent.setup();
		render(RegisterPage);
		await fillForm(user);
		await user.click(screen.getByRole('button'));

		await waitFor(() =>
			expect(mockToasts.error).toHaveBeenCalledWith(expect.stringMatching(/unterstützt.*nicht/i))
		);
		expect(mockAuth.register).not.toHaveBeenCalled();
		expect(mockCaptcha.refresh).toHaveBeenCalled();
	});
});
