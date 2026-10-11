import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi } from 'vitest';
import LoginPage from '../../routes/login/+page.svelte';
import RegisterPage from '../../routes/register/+page.svelte';

// Issue #96: /login und /register verlinken auf die Zugangsanfrage — auch bei deaktivierter Registrierung.

vi.mock('$lib/stores/auth.svelte', () => ({
	auth: { loading: false, login: vi.fn(), register: vi.fn() }
}));
vi.mock('$lib/stores/config.svelte', () => ({
	appConfig: { allowRegistration: false, loaded: true }
}));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { error: vi.fn(), success: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		listRegionen: vi.fn(() => Promise.resolve([])),
		getUntersteRegionen: vi.fn(() => Promise.resolve([]))
	}
}));
vi.mock('$lib/captcha', () => ({
	CaptchaUnsupportedError: class extends Error {},
	startCaptcha: () => ({ solution: vi.fn(), refresh: vi.fn(), dispose: vi.fn() })
}));

describe('Links zur Zugangsanfrage (Issue #96)', () => {
	it('/login verlinkt auf /zugang-anfragen', () => {
		render(LoginPage);
		const link = screen.getByRole('link', { name: 'Zugang als Ligaleiter anfragen' });
		expect(link).toHaveAttribute('href', '/zugang-anfragen');
	});

	it('/login: der Link enthält nicht das Wort „registrieren"', () => {
		render(LoginPage);
		expect(screen.queryByRole('link', { name: /registrieren/i })).not.toBeInTheDocument();
	});

	it('/register verlinkt auf /zugang-anfragen', () => {
		render(RegisterPage);
		const link = screen.getByRole('link', { name: 'Zugang als Ligaleiter anfragen' });
		expect(link).toHaveAttribute('href', '/zugang-anfragen');
	});
});
