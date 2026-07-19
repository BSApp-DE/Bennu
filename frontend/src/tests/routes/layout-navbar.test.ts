import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LayoutWrapper from './LayoutWrapper.svelte';

// Regression-Test für Issue #135: Ein User mit den Rollen Sportleiter UND
// Ausrichter gleichzeitig (nicht Staff) sah in der Navbar nur "Durchführung",
// nicht "Verwaltung" — showVerwaltungLink schloss run_wettkampftag exklusiv
// aus statt beide Bedingungen unabhängig zu prüfen.
const mockAuth = vi.hoisted(() => ({
	isAuthenticated: true,
	accessToken: 'token',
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

describe('+layout.svelte Navbar-Sichtbarkeit', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.isAuthenticated = true;
		mockAuth.user = { is_staff: false, username: 'u' };
		mockAuth.hasPermission.mockReturnValue(false);
	});

	// "Verwaltung"/"Durchführung" erscheinen sowohl als Nav-Link als auch als
	// Dropdown-Item -> getAllByRole/queryAllByRole statt getByRole/queryByRole.

	it('zeigt Verwaltung UND Durchführung bei Doppelrolle Sportleiter+Ausrichter', () => {
		mockAuth.hasPermission.mockImplementation(
			(p: string) => p === 'vereinsverwaltung.view_verein' || p === 'wettkampf.run_wettkampftag'
		);
		render(LayoutWrapper);
		expect(screen.getAllByRole('link', { name: /verwaltung/i }).length).toBeGreaterThan(0);
		expect(screen.getAllByRole('link', { name: /durchführung/i }).length).toBeGreaterThan(0);
	});

	it('zeigt nur Durchführung für reinen Ausrichter (kein Verwaltungs-Recht)', () => {
		mockAuth.hasPermission.mockImplementation((p: string) => p === 'wettkampf.run_wettkampftag');
		render(LayoutWrapper);
		expect(screen.queryAllByRole('link', { name: /verwaltung/i })).toHaveLength(0);
		expect(screen.getAllByRole('link', { name: /durchführung/i }).length).toBeGreaterThan(0);
	});

	it('zeigt nur Verwaltung für reinen Sportleiter (kein Ausrichter-Recht)', () => {
		mockAuth.hasPermission.mockImplementation((p: string) => p === 'vereinsverwaltung.view_verein');
		render(LayoutWrapper);
		expect(screen.getAllByRole('link', { name: /verwaltung/i }).length).toBeGreaterThan(0);
		expect(screen.queryAllByRole('link', { name: /durchführung/i })).toHaveLength(0);
	});
});
