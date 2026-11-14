import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import WidgetNaechsteWettkampftage from '../../lib/components/homepage/WidgetNaechsteWettkampftage.svelte';
import HomePage from '../../routes/+page.svelte';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	isAuthenticated: false,
	user: null,
	hasPermission: vi.fn((_p: string) => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/homepage', () => ({
	homepageApi: { getNaechsteTermine: vi.fn(), getConfig: vi.fn() }
}));

import { homepageApi } from '$lib/api/homepage';
import { toastFromError } from '$lib/stores/toast.svelte';

const getTermine = homepageApi.getNaechsteTermine as ReturnType<typeof vi.fn>;

function termin(id: number, ligaId: number, liga: string, over: Record<string, unknown> = {}) {
	return {
		id,
		datum: '2026-11-08',
		tag: 1,
		ortsname: 'Ditzingen',
		ortsinfo: 'Alfred-Fögen Halle',
		beginn: '14:00',
		ausrichter_name: 'SGi Ditzingen',
		veranstaltung_name: `${liga} 2026`,
		liga_name: liga,
		liga_id: ligaId,
		veranstaltung_id: ligaId * 10,
		...over
	};
}

const TAG1 = {
	datum: '2026-11-08',
	anzahl: 5,
	ligen: [
		{ id: 1, name: 'Badenliga' },
		{ id: 2, name: 'Bayernliga' },
		{ id: 3, name: 'Hessenliga' },
		{ id: 4, name: 'Pfalzliga' },
		{ id: 5, name: 'Württembergliga' }
	],
	termine: [
		termin(101, 1, 'Badenliga'),
		termin(102, 2, 'Bayernliga'),
		termin(103, 3, 'Hessenliga'),
		termin(104, 4, 'Pfalzliga'),
		termin(105, 5, 'Württembergliga', {
			ortsname: '',
			ortsinfo: '',
			beginn: '',
			ausrichter_name: null
		})
	]
};
const TAG2 = {
	datum: '2026-12-06',
	anzahl: 1,
	ligen: [{ id: 5, name: 'Württembergliga' }],
	termine: [
		termin(201, 5, 'Württembergliga', {
			datum: '2026-12-06',
			tag: 2,
			ortsname: 'Altheim',
			ortsinfo: ''
		})
	]
};

describe('Widget Nächste Wettkampftage — nach Datum gruppiert (Issue #167)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		getTermine.mockResolvedValue([TAG1, TAG2]);
	});

	async function ready(props: { count?: number } = {}) {
		render(WidgetNaechsteWettkampftage, props);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return userEvent.setup();
	}

	const kopf = (datum: RegExp) =>
		screen.getAllByRole('button').find((b) => datum.test(b.textContent ?? '')) as HTMLElement;

	it('zeigt Spinner, lädt mit der konfigurierten Anzahl Termintage und gruppiert nach Datum', async () => {
		render(WidgetNaechsteWettkampftage, { count: 7 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(getTermine).toHaveBeenCalledWith(7);
		const koepfe = screen.getAllByRole('button');
		expect(koepfe).toHaveLength(2);
		expect(koepfe[0].textContent).toMatch(/08\.11\.2026/);
		expect(koepfe[1].textContent).toMatch(/06\.12\.2026/);
	});

	it('nutzt ohne Konfiguration den Default 5', async () => {
		await ready();
		expect(getTermine).toHaveBeenCalledWith(5);
	});

	it('zeigt je Datum die Anzahl (Singular/Plural)', async () => {
		await ready();
		expect(kopf(/08\.11\.2026/).textContent).toContain('5 Termine');
		expect(kopf(/06\.12\.2026/).textContent).toContain('1 Termin');
		expect(kopf(/06\.12\.2026/).textContent).not.toContain('1 Termine');
	});

	it('zeigt höchstens drei Liga-Badges und „+N“ für die übrigen (mit Namen im Title)', async () => {
		await ready();
		const k = kopf(/08\.11\.2026/);
		for (const name of ['Badenliga', 'Bayernliga', 'Hessenliga']) {
			expect(within(k).getByText(name)).toBeInTheDocument();
		}
		expect(within(k).queryByText('Pfalzliga')).not.toBeInTheDocument();
		const mehr = within(k).getByText('+2');
		expect(mehr).toHaveAttribute('title', 'Pfalzliga, Württembergliga');
		// eine einzelne Liga hat kein „+N“
		expect(within(kopf(/06\.12\.2026/)).getByText('Württembergliga')).toBeInTheDocument();
		expect(within(kopf(/06\.12\.2026/)).queryByText(/^\+/)).not.toBeInTheDocument();
	});

	it('klappt den ersten Termintag beim Laden auf, die übrigen sind zu', async () => {
		await ready();
		expect(kopf(/08\.11\.2026/)).toHaveAttribute('aria-expanded', 'true');
		expect(kopf(/06\.12\.2026/)).toHaveAttribute('aria-expanded', 'false');
		expect(screen.getAllByRole('table')).toHaveLength(1);
		expect(document.getElementById('termine-2026-11-08')).toBeInTheDocument();
		expect(document.getElementById('termine-2026-12-06')).toBeNull();
		expect(kopf(/08\.11\.2026/)).toHaveAttribute('aria-controls', 'termine-2026-11-08');
	});

	it('zeigt im aufgeklappten Tag alle Termine mit Liga-Link, Veranstaltung, Ort, Beginn und Ausrichter', async () => {
		await ready();
		const tabelle = screen.getByRole('table');
		expect(within(tabelle).getAllByRole('row')).toHaveLength(1 + 5); // Kopf + 5 Termine
		expect(within(tabelle).getByRole('link', { name: 'Badenliga' })).toHaveAttribute(
			'href',
			'/ligen/1'
		);
		expect(within(tabelle).getByText('Badenliga 2026 · Tag 1')).toBeInTheDocument();
		expect(within(tabelle).getAllByText('Ditzingen').length).toBe(4);
		expect(within(tabelle).getAllByText('Alfred-Fögen Halle').length).toBe(4);
		expect(within(tabelle).getAllByText('14:00').length).toBe(4);
		expect(within(tabelle).getAllByText('SGi Ditzingen').length).toBe(4);
		// fehlende Angaben als Gedankenstrich
		const zeile = within(tabelle).getByRole('link', { name: 'Württembergliga' }).closest('tr')!;
		expect(within(zeile).getAllByText('—')).toHaveLength(3);
	});

	it('klappt per Klick auf und zu', async () => {
		const user = await ready();
		await user.click(kopf(/06\.12\.2026/));
		expect(kopf(/06\.12\.2026/)).toHaveAttribute('aria-expanded', 'true');
		expect(screen.getAllByRole('table')).toHaveLength(2);
		expect(screen.getByText('Altheim')).toBeInTheDocument();
		await user.click(kopf(/08\.11\.2026/));
		expect(kopf(/08\.11\.2026/)).toHaveAttribute('aria-expanded', 'false');
		expect(screen.getAllByRole('table')).toHaveLength(1);
		await user.click(kopf(/06\.12\.2026/));
		expect(screen.queryByRole('table')).not.toBeInTheDocument();
	});

	it('ist per Tastatur bedienbar (Enter und Leertaste)', async () => {
		const user = await ready();
		kopf(/06\.12\.2026/).focus();
		await user.keyboard('{Enter}');
		expect(kopf(/06\.12\.2026/)).toHaveAttribute('aria-expanded', 'true');
		await user.keyboard(' ');
		expect(kopf(/06\.12\.2026/)).toHaveAttribute('aria-expanded', 'false');
	});

	it('beschriftet den Button mit dem Datum (Title) zum Auf- und Zuklappen', async () => {
		const user = await ready();
		expect(kopf(/06\.12\.2026/).getAttribute('title')).toMatch(
			/Termine am .*06\.12\.2026 anzeigen/
		);
		await user.click(kopf(/06\.12\.2026/));
		expect(kopf(/06\.12\.2026/).getAttribute('title')).toMatch(
			/Termine am .*06\.12\.2026 ausblenden/
		);
	});

	it('zeigt einen Leerzustand ohne Termine', async () => {
		getTermine.mockResolvedValue([]);
		await ready();
		expect(screen.getByText('Aktuell keine Wettkampftage geplant.')).toBeInTheDocument();
		expect(screen.queryAllByRole('button')).toHaveLength(0);
	});

	it('meldet Ladefehler per Toast und beendet den Spinner', async () => {
		getTermine.mockRejectedValue(new Error('boom'));
		render(WidgetNaechsteWettkampftage);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
	});

	it('viele Termine an einem Tag erscheinen als einzelne Gruppe (Kernproblem des Tickets)', async () => {
		const viele = Array.from({ length: 12 }, (_, i) => termin(300 + i, i + 1, `Liga ${i + 1}`));
		getTermine.mockResolvedValue([
			{
				datum: '2026-11-08',
				anzahl: 12,
				ligen: viele.map((t) => ({ id: t.liga_id, name: t.liga_name })),
				termine: viele
			},
			TAG2
		]);
		await ready();
		expect(screen.getAllByRole('button')).toHaveLength(2);
		expect(kopf(/08\.11\.2026/).textContent).toContain('12 Termine');
		expect(kopf(/08\.11\.2026/).textContent).toContain('+9');
		expect(kopf(/06\.12\.2026/)).toBeInTheDocument(); // der nächste Termintag bleibt sichtbar
	});
});

describe('Startseite bindet das gruppierte Widget ein', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		getTermine.mockResolvedValue([TAG1]);
	});

	it('übergibt count als Anzahl Termintage', async () => {
		(homepageApi.getConfig as ReturnType<typeof vi.fn>).mockResolvedValue({
			widgets: [{ id: 'w1', type: 'naechste_wettkampftage', count: 3 }]
		});
		render(HomePage);
		expect(await screen.findByText(/08\.11\.2026/)).toBeInTheDocument();
		expect(getTermine).toHaveBeenCalledWith(3);
	});

	it('nutzt ohne gespeicherte Anzahl 5', async () => {
		(homepageApi.getConfig as ReturnType<typeof vi.fn>).mockResolvedValue({
			widgets: [{ id: 'w1', type: 'naechste_wettkampftage' }]
		});
		render(HomePage);
		await screen.findByText(/08\.11\.2026/);
		expect(getTermine).toHaveBeenCalledWith(5);
	});
});
