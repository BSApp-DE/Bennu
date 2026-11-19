import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import WidgetNaechsteWettkampftage from '../../lib/components/homepage/WidgetNaechsteWettkampftage.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/homepage', () => ({ homepageApi: { getNaechsteTermine: vi.fn() } }));

import { homepageApi } from '$lib/api/homepage';

const getTermine = homepageApi.getNaechsteTermine as ReturnType<typeof vi.fn>;

function tag(datum: string, anzahl: number, basis: number) {
	return {
		date: datum,
		count: anzahl,
		leagues: [{ id: basis, name: `Liga ${basis}` }],
		appointments: Array.from({ length: anzahl }, (_, j) => ({
			id: basis * 100 + j,
			date: datum,
			day_number: 1,
			location_name: 'Ort',
			location_info: '',
			start_time: '10:00',
			host_name: null,
			event_name: 'V',
			league_name: `Liga ${basis}-${j + 1}`,
			league_id: basis,
			event_id: basis
		}))
	};
}

describe('Widget Nächste Wettkampftage — abwechselnd graue Zeilen (Issue #167)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		// Tag 1: 5 Termine (Vorschau 2), Tag 2: 2 Termine, Tag 3: 1 Termin
		getTermine.mockResolvedValue([
			tag('2026-12-01', 5, 1),
			tag('2026-12-02', 2, 2),
			tag('2026-12-03', 1, 3)
		]);
	});

	async function ready() {
		render(WidgetNaechsteWettkampftage, { count: 3 });
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return userEvent.setup();
	}

	/** Terminzeilen (mit Liga-Link) in Anzeigereihenfolge über alle Termintage */
	const terminZeilen = () =>
		[...document.querySelectorAll('tbody tr')].filter((tr) =>
			tr.querySelector('a')
		) as HTMLElement[];
	const grau = (tr: Element) => tr.classList.contains('termin-grau');

	it('färbt jede zweite Terminzeile grau, beginnend mit weiß', async () => {
		await ready();
		const zeilen = terminZeilen();
		expect(zeilen).toHaveLength(5); // 2 + 2 + 1
		expect(zeilen.map(grau)).toEqual([false, true, false, true, false]);
	});

	it('wechselt die Farbe durchgehend über Tagesgrenzen hinweg', async () => {
		await ready();
		const zeilen = terminZeilen();
		// Tag 1 endet mit grau → die erste Zeile von Tag 2 ist wieder weiß
		expect(grau(zeilen[1])).toBe(true);
		expect(grau(zeilen[2])).toBe(false);
	});

	it('berechnet die Farben nach dem Aufklappen eines Tages neu (weiter durchgehend)', async () => {
		const user = await ready();
		await user.click(within(document.getElementById('termine-2026-12-01')!).getByRole('button'));
		const zeilen = terminZeilen();
		expect(zeilen).toHaveLength(8); // 5 + 2 + 1
		expect(zeilen.map(grau)).toEqual(
			[false, true, false, true, false, true, false, true].map((_, i) => i % 2 === 1)
		);
		// kein Farbfehler an der Tagesgrenze: Tag 1 (5 Zeilen) endet weiß, Tag 2 beginnt grau
		expect(grau(zeilen[4])).toBe(false);
		expect(grau(zeilen[5])).toBe(true);
	});

	it('färbt weder die Button-Zeile noch die verbundene Datumszelle noch den Tabellenkopf', async () => {
		await ready();
		const g1 = document.getElementById('termine-2026-12-01')!;
		const buttonZeile = within(g1).getByRole('button').closest('tr')!;
		expect(grau(buttonZeile)).toBe(false);
		const datumsZelle = g1.querySelector('th')!;
		expect(datumsZelle.classList.contains('termine-datum')).toBe(true);
		expect(grau(datumsZelle)).toBe(false);
		expect(document.querySelector('thead tr')!.classList.contains('termin-grau')).toBe(false);
	});

	it('ein einzelner Termin bleibt weiß', async () => {
		getTermine.mockResolvedValue([tag('2026-12-03', 1, 3)]);
		await ready();
		expect(terminZeilen().map(grau)).toEqual([false]);
	});
});
