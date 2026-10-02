import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LayoutWrapper from './LayoutWrapper.svelte';

// Regression: Der Registrieren-Link in der Navbar war ohne Mouse-Over unsichtbar (weißer Text auf
// weißer Navbar). Ursache: als NavLink (.nav-link) gerendert, dessen `background: none` das
// .btn-primary überschreibt. Er muss ein echter Button (.btn) ohne .nav-link sein.
const mockAuth = vi.hoisted(() => ({
	isAuthenticated: false,
	accessToken: null,
	user: null,
	hasPermission: vi.fn((_p: string) => false),
	hasGroup: vi.fn((_p: string) => false),
	init: vi.fn(async () => {}),
	logout: vi.fn()
}));
const mockAppConfig = vi.hoisted(() => ({
	allowRegistration: true,
	impressumUrl: '',
	datenschutzUrl: '',
	loaded: true,
	load: vi.fn()
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/config.svelte', () => ({ appConfig: mockAppConfig }));
vi.mock('$lib/stores/einstellungen.svelte', () => ({
	einstellungen: { aktuellesSportjahr: 2025, loaded: true, load: vi.fn() }
}));
vi.mock('$lib/api/nachrichten', () => ({
	nachrichtenApi: { ungelesenAnzahl: vi.fn(async () => ({ anzahl: 0 })) }
}));

describe('+layout.svelte — Registrieren-Link (ausgeloggt)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAppConfig.allowRegistration = true;
	});

	it('rendert „Als Verein registrieren“ als sichtbarer Button, nicht als .nav-link', () => {
		render(LayoutWrapper);
		const link = screen.getByRole('link', { name: 'Als Verein registrieren' });
		expect(link).toHaveAttribute('href', '/register');
		expect(link).toHaveClass('btn', 'btn-primary');
		expect(link).not.toHaveClass('nav-link');
	});

	it('zeigt den Link nicht, wenn die Registrierung deaktiviert ist', () => {
		mockAppConfig.allowRegistration = false;
		render(LayoutWrapper);
		expect(screen.queryByRole('link', { name: 'Als Verein registrieren' })).not.toBeInTheDocument();
	});
});
