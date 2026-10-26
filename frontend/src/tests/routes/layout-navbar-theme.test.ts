import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LayoutWrapper from './LayoutWrapper.svelte';

// Issue #108 — Theme-Umschalter (Hell / Dunkel / System) in der Navbar, für Gäste und
// eingeloggte User.
const mockAuth = vi.hoisted(() => ({
	isAuthenticated: false,
	accessToken: null as string | null,
	user: null as null | { is_staff: boolean; username: string },
	hasPermission: vi.fn((_p: string) => false),
	hasGroup: vi.fn((_p: string) => false),
	init: vi.fn(async () => {}),
	logout: vi.fn()
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/config.svelte', () => ({
	appConfig: {
		allowRegistration: false,
		impressumUrl: '',
		datenschutzUrl: '',
		loaded: true,
		load: vi.fn()
	}
}));
vi.mock('$lib/stores/einstellungen.svelte', () => ({
	einstellungen: { aktuellesSportjahr: 2025, loaded: true, load: vi.fn() }
}));
vi.mock('$lib/api/nachrichten', () => ({
	nachrichtenApi: { ungelesenAnzahl: vi.fn(async () => ({ anzahl: 0 })) }
}));

// Die Menüeinträge stehen auch bei geschlossenem Dropdown im DOM (CSS fehlt in happy-dom).
const toggle = () => screen.getByRole('button', { name: 'Farbschema' });
const item = (label: string) =>
	[...document.querySelectorAll<HTMLElement>('.dropdown-item')].find(
		(i) => i.textContent?.trim() === label
	)!;

describe('+layout.svelte Theme-Umschalter', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		localStorage.clear();
		delete document.documentElement.dataset.bsTheme;
		window.matchMedia = vi.fn(
			() =>
				({
					matches: false,
					addEventListener: vi.fn(),
					removeEventListener: vi.fn()
				}) as unknown as MediaQueryList
		);
		mockAuth.isAuthenticated = false;
		mockAuth.accessToken = null;
		mockAuth.user = null;
	});

	it('ist für Gäste vorhanden und bietet Hell, Dunkel und System an', () => {
		render(LayoutWrapper);
		expect(toggle()).toBeInTheDocument();
		for (const label of ['Hell', 'Dunkel', 'System']) expect(item(label)).toBeTruthy();
	});

	it('ist auch für eingeloggte User vorhanden', () => {
		mockAuth.isAuthenticated = true;
		mockAuth.accessToken = 'token';
		mockAuth.user = { is_staff: false, username: 'u' };
		render(LayoutWrapper);
		expect(toggle()).toBeInTheDocument();
	});

	it('Default ist System (aktiv markiert)', () => {
		render(LayoutWrapper);
		expect(item('System')).toHaveClass('active');
		expect(item('Hell')).not.toHaveClass('active');
	});

	it('Auswahl von Dunkel setzt data-bs-theme, speichert sie und markiert den Eintrag', async () => {
		render(LayoutWrapper);
		await userEvent.click(toggle());
		await userEvent.click(item('Dunkel'));
		expect(document.documentElement.dataset.bsTheme).toBe('dark');
		expect(localStorage.getItem('theme')).toBe('dark');
		expect(item('Dunkel')).toHaveClass('active');
		expect(item('System')).not.toHaveClass('active');
	});

	it('Auswahl von Hell wechselt zurück', async () => {
		localStorage.setItem('theme', 'dark');
		render(LayoutWrapper);
		await userEvent.click(item('Hell'));
		expect(document.documentElement.dataset.bsTheme).toBe('light');
		expect(localStorage.getItem('theme')).toBe('light');
	});
});
