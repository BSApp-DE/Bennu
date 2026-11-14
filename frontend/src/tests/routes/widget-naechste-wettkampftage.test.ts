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

describe('Widget Nächste Wettkampftage — nach Datum gruppiert mit Vorschau (Issue #167)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		getTermine.mockResolvedValue([TAG1, TAG2]);
	});

	async function ready(props: { count?: number } = {}) {
		render(WidgetNaechsteWettkampftage, props);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return userEvent.setup();
	}

	/** Listenelement (Gruppe) eines Datums */
	const gruppe = (datum: RegExp) =>
		screen.getAllByRole('listitem').find((li) => datum.test(li.textContent ?? '')) as HTMLElement;
	const zeilen = (g: HTMLElement) => within(g).getAllByRole('row').slice(1); // ohne Tabellenkopf
	const mehrButton = (g: HTMLElement) => within(g).queryByRole('button');

	it('zeigt Spinner, lädt mit der konfigurierten Anzahl Termintage und gruppiert nach Datum', async () => {
		render(WidgetNaechsteWettkampftage, { count: 7 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(getTermine).toHaveBeenCalledWith(7);
		const gruppen = screen.getAllByRole('listitem');
		expect(gruppen).toHaveLength(2);
		expect(gruppen[0].textContent).toMatch(/08\.11\.2026/);
		expect(gruppen[1].textContent).toMatch(/06\.12\.2026/);
	});

	it('nutzt ohne Konfiguration den Default 5', async () => {
		await ready();
		expect(getTermine).toHaveBeenCalledWith(5);
	});

	it('zeigt je Datum die Anzahl (Singular/Plural)', async () => {
		await ready();
		expect(gruppe(/08\.11\.2026/).textContent).toContain('5 Termine');
		expect(gruppe(/06\.12\.2026/).textContent).toContain('1 Termin');
		expect(gruppe(/06\.12\.2026/).textContent).not.toContain('1 Termine');
	});

	it('zeigt höchstens drei Liga-Badges und „+N“ für die übrigen (mit Namen im Title)', async () => {
		await ready();
		const g = gruppe(/08\.11\.2026/);
		const badges = g.querySelector('.termine-ligen') as HTMLElement;
		for (const name of ['Badenliga', 'Bayernliga', 'Hessenliga']) {
			expect(within(badges).getByText(name)).toBeInTheDocument();
		}
		expect(within(badges).queryByText('Pfalzliga')).not.toBeInTheDocument();
		expect(within(badges).getByText('+2')).toHaveAttribute('title', 'Pfalzliga, Württembergliga');
		const einzel = gruppe(/06\.12\.2026/).querySelector('.termine-ligen') as HTMLElement;
		expect(within(einzel).getByText('Württembergliga')).toBeInTheDocument();
		expect(within(einzel).queryByText(/^\+/)).not.toBeInTheDocument();
	});

	it('zeigt alle Termintage offen mit nur den ersten zwei Terminen je Tag', async () => {
		await ready();
		const g1 = gruppe(/08\.11\.2026/);
		expect(zeilen(g1)).toHaveLength(2);
		expect(within(g1).getByRole('link', { name: 'Badenliga' })).toBeInTheDocument();
		expect(within(g1).getByRole('link', { name: 'Bayernliga' })).toBeInTheDocument();
		expect(within(g1).queryByRole('link', { name: 'Hessenliga' })).not.toBeInTheDocument();
		// der zweite Tag ist ebenfalls sofort sichtbar (kein Klick nötig)
		expect(zeilen(gruppe(/06\.12\.2026/))).toHaveLength(1);
		expect(screen.getAllByRole('table')).toHaveLength(2);
	});

	it('zeigt den „weitere anzeigen“-Button nur, wenn es mehr als zwei Termine gibt', async () => {
		await ready();
		expect(mehrButton(gruppe(/08\.11\.2026/))).toHaveTextContent('3 weitere Termine anzeigen');
		expect(mehrButton(gruppe(/06\.12\.2026/))).toBeNull();
	});

	it('Grenzfälle: genau 2 Termine ohne Button, 3 Termine mit „1 weiteren Termin anzeigen“', async () => {
		getTermine.mockResolvedValue([
			{ ...TAG1, anzahl: 2, termine: TAG1.termine.slice(0, 2) },
			{ ...TAG2, datum: '2026-12-13', anzahl: 3, termine: TAG1.termine.slice(0, 3) }
		]);
		await ready();
		expect(mehrButton(gruppe(/08\.11\.2026/))).toBeNull();
		expect(zeilen(gruppe(/08\.11\.2026/))).toHaveLength(2);
		expect(mehrButton(gruppe(/13\.12\.2026/))).toHaveTextContent('1 weiteren Termin anzeigen');
	});

	it('klappt per Klick die restlichen Termine des Tages auf und wieder zu', async () => {
		const user = await ready();
		const g1 = gruppe(/08\.11\.2026/);
		const knopf = mehrButton(g1)!;
		expect(knopf).toHaveAttribute('aria-expanded', 'false');
		expect(knopf).toHaveAttribute('aria-controls', 'termine-2026-11-08');
		await user.click(knopf);
		expect(zeilen(g1)).toHaveLength(5);
		expect(within(g1).getByRole('link', { name: 'Württembergliga' })).toBeInTheDocument();
		expect(mehrButton(g1)).toHaveAttribute('aria-expanded', 'true');
		expect(mehrButton(g1)).toHaveTextContent('Weniger anzeigen');
		await user.click(mehrButton(g1)!);
		expect(zeilen(g1)).toHaveLength(2);
		expect(mehrButton(g1)).toHaveTextContent('3 weitere Termine anzeigen');
	});

	it('klappt jeden Tag unabhängig voneinander auf', async () => {
		const viele = Array.from({ length: 4 }, (_, i) => termin(400 + i, i + 1, `Liga ${i + 1}`));
		getTermine.mockResolvedValue([
			TAG1,
			{ datum: '2026-12-06', anzahl: 4, ligen: [{ id: 9, name: 'X' }], termine: viele }
		]);
		const user = await ready();
		await user.click(mehrButton(gruppe(/06\.12\.2026/))!);
		expect(zeilen(gruppe(/06\.12\.2026/))).toHaveLength(4);
		expect(zeilen(gruppe(/08\.11\.2026/))).toHaveLength(2); // der andere Tag bleibt in der Vorschau
	});

	it('ist per Tastatur bedienbar (Enter und Leertaste)', async () => {
		const user = await ready();
		const g1 = gruppe(/08\.11\.2026/);
		mehrButton(g1)!.focus();
		await user.keyboard('{Enter}');
		expect(zeilen(g1)).toHaveLength(5);
		await user.keyboard(' ');
		expect(zeilen(g1)).toHaveLength(2);
	});

	it('zeigt in den Zeilen Liga-Link, Veranstaltung, Ort, Beginn und Ausrichter', async () => {
		const user = await ready();
		await user.click(mehrButton(gruppe(/08\.11\.2026/))!);
		const tabelle = within(gruppe(/08\.11\.2026/)).getByRole('table');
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

	it('viele Termine an einem Tag: Vorschau mit zwei Terminen, der nächste Tag bleibt sichtbar', async () => {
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
		const g1 = gruppe(/08\.11\.2026/);
		expect(g1.textContent).toContain('12 Termine');
		expect(g1.textContent).toContain('+9');
		expect(zeilen(g1)).toHaveLength(2);
		expect(mehrButton(g1)).toHaveTextContent('10 weitere Termine anzeigen');
		expect(zeilen(gruppe(/06\.12\.2026/))).toHaveLength(1); // ohne Klick sichtbar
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
