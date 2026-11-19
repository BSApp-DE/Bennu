import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import DurchfuehrungTagPage from '../../routes/durchfuehrung/[tag_id]/+page.svelte';
import type { Veranstaltung, Wettkampftag } from '$lib/api/wettkampf';
import type { WettkampftagVerbindungen } from '$lib/api/wettkampf';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { is_staff: true, username: 'staff', email: 'a@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn((_perm: string) => true),
	hasGroup: vi.fn(() => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/'),
		params: { tag_id: '1' },
		data: {},
		route: { id: null },
		status: 200,
		error: null,
		form: undefined,
		state: {}
	}),
	navigating: readable(null),
	updated: readable(false)
}));
vi.mock('$lib/api/wettkampf', () => ({
	wettkampfApi: {
		getWettkampftag: vi.fn(),
		getSpielplan: vi.fn(),
		getVeranstaltung: vi.fn(),
		getTabelle: vi.fn(),
		listWettkampftage: vi.fn(),
		getWettkampftagVerbindungen: vi.fn(),
		generateWettkampftagPin: vi.fn(),
		deleteWettkampftagPin: vi.fn(),
		trenneVerbindung: vi.fn(),
		trenneAlleVerbindungen: vi.fn(),
		advanceBracket: vi.fn(),
		createSpielplan: vi.fn(),
		deleteSpielplan: vi.fn(),
		setStartaufstellung: vi.fn()
	}
}));
vi.mock('$lib/api/druckvorlagen', () => ({
	druckvorlagenApi: { list: vi.fn() }
}));
vi.mock('$lib/pdf/print', () => ({
	fetchDruckdaten: vi.fn(),
	generatePdfBytes: vi.fn(),
	downloadPdfBytes: vi.fn()
}));

import { wettkampfApi } from '$lib/api/wettkampf';
import { druckvorlagenApi } from '$lib/api/druckvorlagen';
import { fetchDruckdaten, generatePdfBytes } from '$lib/pdf/print';
import { toastFromError } from '$lib/stores/toast.svelte';

const wettkampftag: Wettkampftag = {
	id: 1,
	event_id: 1,
	event_name: 'Testliga',
	event_phase: 2,
	day_number: 1,
	date: '2026-06-15',
	street: '',
	postal_code: '',
	location_name: '',
	location_info: '',
	start_time: '10:00',
	host_id: null,
	host_name: null,
	total_matches: 0,
	scored_matches: 0,
	league_mode: 1
};

const veranstaltung: Veranstaltung = {
	id: 1,
	name: 'Testliga',
	sport_year: 2026,
	league_id: 1,
	league_name: 'Testliga',
	league_managers: [{ id: 1, email: 'liga@example.com' }],
	registration_deadline: '2026-01-01',
	size: 4,
	phase: 2,
	has_custom_schedule: false
};

const api = wettkampfApi as unknown as Record<string, ReturnType<typeof vi.fn>>;

const conn = (id: number, name: string, lastActive: string | null = null) => ({
	id,
	device_name: name,
	fingerprint: `A${id}B${id}`,
	connected_since: '2026-06-15T08:00:00Z',
	last_active: lastActive,
	expires_at: '2026-06-16T23:59:59Z',
	is_valid: true
});

function state(partial: Partial<WettkampftagVerbindungen>): WettkampftagVerbindungen {
	return { pin: null, connections: [], app_link: null, ...partial };
}

describe('Durchführung Wettkampftag-Detail — App-Verbindungen (Issue #201)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.hasPermission.mockReturnValue(true);
		mockAuth.user.is_staff = true;
		api.getWettkampftag.mockResolvedValue(wettkampftag);
		api.getVeranstaltung.mockResolvedValue(veranstaltung);
		api.getTabelle.mockResolvedValue([]);
		api.getSpielplan.mockResolvedValue([]);
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(fetchDruckdaten as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(generatePdfBytes as ReturnType<typeof vi.fn>).mockResolvedValue(new Uint8Array());
	});

	it('zeigt den Leerzustand, wenn das Backend 404 liefert', async () => {
		api.getWettkampftagVerbindungen.mockRejectedValue(new Error('not found'));
		render(DurchfuehrungTagPage);
		expect(await screen.findByText('Noch keine App verbunden.')).toBeInTheDocument();
		expect(screen.getByRole('button', { name: /Neuen PIN erzeugen/ })).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: /PIN widerrufen/ })).not.toBeInTheDocument();
	});

	it('zeigt PIN und Verbindungstabelle mit Gerätename und Kennung', async () => {
		api.getWettkampftagVerbindungen.mockResolvedValue(
			state({
				pin: { code: 'ABC234', valid_until: '2099-01-01T12:00:00Z', is_valid: true },
				connections: [conn(1, 'Tablet Bahn 1'), conn(2, '<b>Evil</b>')]
			})
		);
		render(DurchfuehrungTagPage);
		expect(await screen.findByText('ABC234')).toBeInTheDocument();
		expect(screen.getByText(/Tablet Bahn 1/)).toBeInTheDocument();
		expect(screen.getByText(/#A1B1/)).toBeInTheDocument();
		// Gerätename wird als Text und nicht als HTML ausgegeben
		expect(screen.getByText(/<b>Evil<\/b>/)).toBeInTheDocument();
		expect(screen.getByRole('button', { name: /Alle trennen/ })).toBeInTheDocument();
		expect(screen.getByRole('button', { name: /PIN widerrufen/ })).toBeInTheDocument();
	});

	it('zeigt "Alle trennen" nur bei mindestens zwei Verbindungen', async () => {
		api.getWettkampftagVerbindungen.mockResolvedValue(state({ connections: [conn(1, 'Solo')] }));
		render(DurchfuehrungTagPage);
		expect(await screen.findByText(/Solo/)).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: /Alle trennen/ })).not.toBeInTheDocument();
	});

	it('trennt eine einzelne Verbindung nach Bestätigung und lädt neu', async () => {
		const user = userEvent.setup();
		let current = state({ connections: [conn(7, 'Tablet A')] });
		api.getWettkampftagVerbindungen.mockImplementation(async () => current);
		api.trenneVerbindung.mockImplementation(async () => {
			current = state({});
		});
		render(DurchfuehrungTagPage);
		await screen.findByText(/Tablet A/);

		await user.click(screen.getByRole('button', { name: /^\s*Trennen/ }));
		expect(await screen.findByText('App trennen?')).toBeInTheDocument();
		const dialog = screen.getByRole('dialog');
		await user.click(within(dialog).getByRole('button', { name: /Trennen/ }));

		await waitFor(() => expect(api.trenneVerbindung).toHaveBeenCalledWith('token', 1, 7));
		expect(await screen.findByText('Noch keine App verbunden.')).toBeInTheDocument();
	});

	it('trennt alle Verbindungen nach Bestätigung', async () => {
		const user = userEvent.setup();
		let current = state({ connections: [conn(1, 'A'), conn(2, 'B')] });
		api.getWettkampftagVerbindungen.mockImplementation(async () => current);
		api.trenneAlleVerbindungen.mockImplementation(async () => {
			current = state({});
		});
		render(DurchfuehrungTagPage);
		await user.click(await screen.findByRole('button', { name: /Alle trennen/ }));
		const dialog = await screen.findByRole('dialog');
		await user.click(within(dialog).getByRole('button', { name: /Alle trennen/ }));
		await waitFor(() => expect(api.trenneAlleVerbindungen).toHaveBeenCalledWith('token', 1));
	});

	it('erzeugt einen neuen PIN und lädt die Liste neu', async () => {
		const user = userEvent.setup();
		let current = state({});
		api.getWettkampftagVerbindungen.mockImplementation(async () => current);
		api.generateWettkampftagPin.mockImplementation(async () => {
			current = state({
				pin: { code: 'XYZ789', valid_until: '2099-01-01T12:00:00Z', is_valid: true }
			});
			return {};
		});
		render(DurchfuehrungTagPage);
		await user.click(await screen.findByRole('button', { name: /Neuen PIN erzeugen/ }));
		expect(await screen.findByText('XYZ789')).toBeInTheDocument();
		expect(api.generateWettkampftagPin).toHaveBeenCalledWith('token', 1);
	});

	it('Fehler beim Trennen führt zu einem Fehler-Toast und die Verbindung bleibt', async () => {
		const user = userEvent.setup();
		api.getWettkampftagVerbindungen.mockResolvedValue(
			state({ connections: [conn(3, 'Tablet X')] })
		);
		api.trenneVerbindung.mockRejectedValue(new Error('boom'));
		render(DurchfuehrungTagPage);
		await screen.findByText(/Tablet X/);
		await user.click(screen.getByRole('button', { name: /^\s*Trennen/ }));
		const dialog = await screen.findByRole('dialog');
		await user.click(within(dialog).getByRole('button', { name: /Trennen/ }));
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		expect(screen.getAllByText(/Tablet X/).length).toBeGreaterThan(0);
	});

	it('blendet den Block ohne Ligaleiter-Recht aus', async () => {
		mockAuth.user.is_staff = false;
		mockAuth.hasPermission.mockImplementation((p: string) => p !== 'wettkampf.change_liga');
		api.getWettkampftagVerbindungen.mockResolvedValue(state({}));
		render(DurchfuehrungTagPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.queryByText('App-Verbindungen')).not.toBeInTheDocument();
		expect(api.getWettkampftagVerbindungen).not.toHaveBeenCalled();
	});
});
