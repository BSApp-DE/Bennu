import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LayoutWrapper from './LayoutWrapper.svelte';

// In der aktiven Rolle Ausrichter erscheint „Verwaltung" nicht in der Navbar (der Ausrichter
// meldet Schützen nur über die Durchführung nach); in anderen Rollen unverändert.
const mockAuth = vi.hoisted(() => ({
	isAuthenticated: true,
	accessToken: 'token',
	activeRole: null as string | null,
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

// Rechte eines Ausrichters laut seed_roles (Auszug): lesende Rechte, die die Durchführung braucht.
const AUSRICHTER_RECHTE = [
	'wettkampf.run_wettkampftag',
	'vereinsverwaltung.view_verein',
	'vereinsverwaltung.view_vereinsmitglied',
	'wettkampf.view_liga',
	'wettkampf.view_veranstaltung'
];

describe('+layout.svelte Navbar — Verwaltung je aktiver Rolle', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.isAuthenticated = true;
		mockAuth.activeRole = null;
		mockAuth.user = { is_staff: false, username: 'u' };
		mockAuth.hasPermission.mockImplementation((p: string) => AUSRICHTER_RECHTE.includes(p));
	});

	it('blendet Verwaltung in der Rolle Ausrichter aus, Durchführung bleibt', () => {
		mockAuth.activeRole = 'AUSRICHTER';
		render(LayoutWrapper);
		expect(screen.queryAllByRole('link', { name: /verwaltung/i })).toHaveLength(0);
		expect(screen.getAllByRole('link', { name: /durchführung/i }).length).toBeGreaterThan(0);
	});

	it('blendet Verwaltung auch für einen Admin in der Rolle Ausrichter aus (is_staff ist dann false)', () => {
		mockAuth.activeRole = 'AUSRICHTER';
		mockAuth.user = { is_staff: false, username: 'admin' };
		render(LayoutWrapper);
		expect(screen.queryAllByRole('link', { name: /verwaltung/i })).toHaveLength(0);
	});

	it('zeigt Verwaltung für dieselben Rechte in der Rolle Sportleiter', () => {
		mockAuth.activeRole = 'SPORTLEITER';
		render(LayoutWrapper);
		expect(screen.getAllByRole('link', { name: /verwaltung/i }).length).toBeGreaterThan(0);
	});

	it('zeigt Verwaltung ohne aktive Rolle unverändert (Vereinigung der Rechte)', () => {
		render(LayoutWrapper);
		expect(screen.getAllByRole('link', { name: /verwaltung/i }).length).toBeGreaterThan(0);
	});
});
