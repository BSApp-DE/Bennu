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
		date: '2026-11-08',
		day_number: 1,
		location_name: 'Ditzingen',
		location_info: 'Alfred-Fögen Halle',
		start_time: '14:00',
		host_name: 'SGi Ditzingen',
		event_name: `${liga} 2026`,
		league_name: liga,
		league_id: ligaId,
		event_id: ligaId * 10,
		...over
	};
}

const TAG1 = {
	date: '2026-11-08',
	count: 5,
	leagues: [
		{ id: 1, name: 'Badenliga' },
		{ id: 2, name: 'Bayernliga' },
		{ id: 3, name: 'Hessenliga' },
		{ id: 4, name: 'Pfalzliga' },
		{ id: 5, name: 'Württembergliga' }
	],
	appointments: [
		termin(101, 1, 'Badenliga'),
		termin(102, 2, 'Bayernliga'),
		termin(103, 3, 'Hessenliga'),
		termin(104, 4, 'Pfalzliga'),
		termin(105, 5, 'Württembergliga', {
			location_name: '',
			location_info: '',
			start_time: '',
			host_name: null
		})
	]
};
const TAG2 = {
	date: '2026-12-06',
	count: 1,
	leagues: [{ id: 5, name: 'Württembergliga' }],
	appointments: [
		termin(201, 5, 'Württembergliga', {
			date: '2026-12-06',
			day_number: 2,
			location_name: 'Altheim',
			location_info: ''
		})
	]
};

describe('Widget Nächste Wettkampftage — eine Tabelle, Termine nach Datum verbunden (Issue #167)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		getTermine.mockResolvedValue([TAG1, TAG2]);
	});

	async function ready(props: { count?: number } = {}) {
		render(WidgetNaechsteWettkampftage, props);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return userEvent.setup();
	}

	/** Gruppe (tbody) eines Termintags, z. B. '2026-11-08' */
	const gruppe = (iso: string) => document.getElementById(`termine-${iso}`) as HTMLElement;
	const termineIn = (g: HTMLElement) => within(g).queryAllByRole('link');
	const datumsZelle = (g: HTMLElement) => g.querySelector('th') as HTMLTableCellElement;
	const mehrButton = (g: HTMLElement) => within(g).queryByRole('button');

	it('zeigt Spinner, lädt mit der konfigurierten Anzahl Termintage und gruppiert nach Datum', async () => {
		render(WidgetNaechsteWettkampftage, { count: 7 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(getTermine).toHaveBeenCalledWith(7);
		expect(datumsZelle(gruppe('2026-11-08')).textContent).toMatch(/08\.11\.2026/);
		expect(datumsZelle(gruppe('2026-12-06')).textContent).toMatch(/06\.12\.2026/);
	});

	it('nutzt ohne Konfiguration den Default 5', async () => {
		await ready();
		expect(getTermine).toHaveBeenCalledWith(5);
	});

	it('nutzt eine einzige Tabelle mit nur einem Tabellenkopf für alle Termintage', async () => {
		await ready();
		expect(screen.getAllByRole('table')).toHaveLength(1);
		const koepfe = screen.getAllByRole('columnheader').map((c) => c.textContent?.trim());
		expect(koepfe).toEqual(['Datum', 'Liga / Veranstaltung', 'Ort', 'Beginn', 'Ausrichter']);
		expect(document.querySelectorAll('thead')).toHaveLength(1);
		expect(document.querySelectorAll('tbody')).toHaveLength(2);
	});

	it('zeigt keine Badges mehr neben dem Datum', async () => {
		await ready();
		expect(document.querySelector('.badge')).toBeNull();
		expect(screen.queryByText(/5 Termine|1 Termin$/)).not.toBeInTheDocument();
		expect(screen.queryByText('+2')).not.toBeInTheDocument();
	});

	it('verbindet die Datumsspalte je Tag über alle Zeilen des Tages (rowspan)', async () => {
		await ready();
		const g1 = gruppe('2026-11-08');
		// 2 Vorschau-Termine + Zeile mit dem „weitere anzeigen“-Button
		expect(datumsZelle(g1)).toHaveAttribute('rowspan', '3');
		expect(g1.querySelectorAll('th')).toHaveLength(1); // das Datum steht nur einmal
		expect(datumsZelle(g1)).toHaveAttribute('scope', 'rowgroup');
		// Tag ohne „mehr“: nur die Termin-Zeile
		expect(datumsZelle(gruppe('2026-12-06'))).toHaveAttribute('rowspan', '1');
	});

	it('zeigt alle Termintage sofort mit nur den ersten zwei Terminen je Tag', async () => {
		await ready();
		const g1 = gruppe('2026-11-08');
		expect(termineIn(g1).map((a) => a.textContent)).toEqual(['Badenliga', 'Bayernliga']);
		expect(termineIn(gruppe('2026-12-06'))).toHaveLength(1);
	});

	it('zeigt den „weitere anzeigen“-Button nur, wenn es mehr als zwei Termine gibt', async () => {
		await ready();
		expect(mehrButton(gruppe('2026-11-08'))).toHaveTextContent('3 weitere Termine anzeigen');
		expect(mehrButton(gruppe('2026-12-06'))).toBeNull();
	});

	it('Grenzfälle: genau 2 Termine ohne Button, 3 Termine mit „1 weiteren Termin anzeigen“', async () => {
		getTermine.mockResolvedValue([
			{ ...TAG1, anzahl: 2, appointments: TAG1.appointments.slice(0, 2) },
			{ ...TAG2, date: '2026-12-13', anzahl: 3, appointments: TAG1.appointments.slice(0, 3) }
		]);
		await ready();
		expect(mehrButton(gruppe('2026-11-08'))).toBeNull();
		expect(termineIn(gruppe('2026-11-08'))).toHaveLength(2);
		expect(datumsZelle(gruppe('2026-11-08'))).toHaveAttribute('rowspan', '2');
		expect(mehrButton(gruppe('2026-12-13'))).toHaveTextContent('1 weiteren Termin anzeigen');
	});

	it('klappt per Klick die restlichen Termine des Tages auf und wieder zu', async () => {
		const user = await ready();
		const g1 = gruppe('2026-11-08');
		const knopf = mehrButton(g1)!;
		expect(knopf).toHaveAttribute('aria-expanded', 'false');
		expect(knopf).toHaveAttribute('aria-controls', 'termine-2026-11-08');
		await user.click(knopf);
		expect(termineIn(g1)).toHaveLength(5);
		expect(within(g1).getByRole('link', { name: 'Württembergliga' })).toBeInTheDocument();
		expect(datumsZelle(g1)).toHaveAttribute('rowspan', '6'); // 5 Termine + Button-Zeile
		expect(mehrButton(g1)).toHaveAttribute('aria-expanded', 'true');
		expect(mehrButton(g1)).toHaveTextContent('Weniger anzeigen');
		await user.click(mehrButton(g1)!);
		expect(termineIn(g1)).toHaveLength(2);
		expect(mehrButton(g1)).toHaveTextContent('3 weitere Termine anzeigen');
	});

	it('klappt jeden Tag unabhängig voneinander auf', async () => {
		const viele = Array.from({ length: 4 }, (_, i) =>
			termin(400 + i, i + 1, `Liga ${i + 1}`, { date: '2026-12-06' })
		);
		getTermine.mockResolvedValue([
			TAG1,
			{ date: '2026-12-06', anzahl: 4, leagues: [{ id: 9, name: 'X' }], appointments: viele }
		]);
		const user = await ready();
		await user.click(mehrButton(gruppe('2026-12-06'))!);
		expect(termineIn(gruppe('2026-12-06'))).toHaveLength(4);
		expect(termineIn(gruppe('2026-11-08'))).toHaveLength(2); // der andere Tag bleibt in der Vorschau
	});

	it('ist per Tastatur bedienbar (Enter und Leertaste)', async () => {
		const user = await ready();
		const g1 = gruppe('2026-11-08');
		mehrButton(g1)!.focus();
		await user.keyboard('{Enter}');
		expect(termineIn(g1)).toHaveLength(5);
		await user.keyboard(' ');
		expect(termineIn(g1)).toHaveLength(2);
	});

	it('zeigt in den Zeilen Liga-Link, Veranstaltung, Ort, Beginn und Ausrichter', async () => {
		const user = await ready();
		await user.click(mehrButton(gruppe('2026-11-08'))!);
		const g1 = gruppe('2026-11-08');
		expect(within(g1).getByRole('link', { name: 'Badenliga' })).toHaveAttribute('href', '/ligen/1');
		expect(within(g1).getByText('Badenliga 2026 · Tag 1')).toBeInTheDocument();
		expect(within(g1).getAllByText('Ditzingen').length).toBe(4);
		expect(within(g1).getAllByText('Alfred-Fögen Halle').length).toBe(4);
		expect(within(g1).getAllByText('14:00').length).toBe(4);
		expect(within(g1).getAllByText('SGi Ditzingen').length).toBe(4);
		// fehlende Angaben als Gedankenstrich
		const zeile = within(g1).getByRole('link', { name: 'Württembergliga' }).closest('tr')!;
		expect(within(zeile).getAllByText('—')).toHaveLength(3);
	});

	it('zeigt einen Leerzustand ohne Termine', async () => {
		getTermine.mockResolvedValue([]);
		await ready();
		expect(screen.getByText('Aktuell keine Wettkampftage geplant.')).toBeInTheDocument();
		expect(screen.queryByRole('table')).not.toBeInTheDocument();
		expect(screen.queryAllByRole('button')).toHaveLength(0);
	});

	it('meldet Ladefehler per Toast und beendet den Spinner', async () => {
		getTermine.mockRejectedValue(new Error('boom'));
		render(WidgetNaechsteWettkampftage);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
	});

	it('viele Termine an einem Tag: Vorschau mit zwei Terminen, der nächste Tag bleibt sichtbar', async () => {
		const viele = Array.from({ length: 12 }, (_, i) => termin(300 + i, i + 1, `Liga ${i + 1}`));
		getTermine.mockResolvedValue([
			{
				date: '2026-11-08',
				count: 12,
				leagues: viele.map((t) => ({ id: t.league_id, name: t.league_name })),
				appointments: viele
			},
			TAG2
		]);
		await ready();
		const g1 = gruppe('2026-11-08');
		expect(termineIn(g1)).toHaveLength(2);
		expect(mehrButton(g1)).toHaveTextContent('10 weitere Termine anzeigen');
		expect(termineIn(gruppe('2026-12-06'))).toHaveLength(1); // ohne Klick sichtbar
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
