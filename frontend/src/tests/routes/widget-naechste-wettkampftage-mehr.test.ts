import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import WidgetNaechsteWettkampftage from '../../lib/components/homepage/WidgetNaechsteWettkampftage.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/homepage', () => ({ homepageApi: { getNaechsteTermine: vi.fn() } }));

import { homepageApi } from '$lib/api/homepage';
import { toastFromError } from '$lib/stores/toast.svelte';

const getTermine = homepageApi.getNaechsteTermine as ReturnType<typeof vi.fn>;

function tag(i: number, anzahl = 1) {
	const datum = `2026-12-${String(i).padStart(2, '0')}`;
	return {
		date: datum,
		count: anzahl,
		leagues: [{ id: i, name: `Liga ${i}` }],
		appointments: Array.from({ length: anzahl }, (_, j) => ({
			id: i * 100 + j,
			date: datum,
			day_number: 1,
			location_name: `Ort ${i}`,
			location_info: '',
			start_time: '10:00',
			host_name: null,
			event_name: `V ${i}`,
			league_name: `Liga ${i}`,
			league_id: i,
			event_id: i
		}))
	};
}

/** Antwort des Backends: die nächsten `n` von `gesamt` vorhandenen Termintagen */
function backend(gesamt: number) {
	return async (n: number) =>
		Array.from({ length: Math.min(n, gesamt) }, (_, i) => tag(i + 1, i === 0 ? 4 : 1));
}

describe('Widget Nächste Wettkampftage — „Nächste Termintage anzeigen“ (Issue #167)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		getTermine.mockImplementation(backend(30));
	});

	async function ready(count = 3) {
		render(WidgetNaechsteWettkampftage, { count });
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return userEvent.setup();
	}

	const knopf = () => document.getElementById('termine-mehr-tage');
	const gruppe = (tagNr: number) =>
		document.getElementById(`termine-2026-12-${String(tagNr).padStart(2, '0')}`);

	it('zeigt unter der Tabelle einen Button, wenn es weitere Termintage geben kann', async () => {
		await ready(3);
		expect(knopf()).toBeInTheDocument();
		expect(knopf()).toHaveTextContent('Nächste 3 Termintage anzeigen');
		expect(document.querySelectorAll('tbody')).toHaveLength(3);
		// der Button steht unterhalb der Tabelle
		const tabelle = screen.getByRole('table');
		expect(
			tabelle.compareDocumentPosition(knopf()!) & Node.DOCUMENT_POSITION_FOLLOWING
		).toBeTruthy();
	});

	it('lädt per Klick die nächsten Termintage nach (Anzahl + Konfiguration)', async () => {
		const user = await ready(3);
		await user.click(knopf()!);
		await waitFor(() => expect(getTermine).toHaveBeenLastCalledWith(6));
		await waitFor(() => expect(document.querySelectorAll('tbody')).toHaveLength(6));
		expect(gruppe(6)).toBeInTheDocument();
		await user.click(knopf()!);
		await waitFor(() => expect(getTermine).toHaveBeenLastCalledWith(9));
		await waitFor(() => expect(document.querySelectorAll('tbody')).toHaveLength(9));
	});

	it('behält aufgeklappte Tage beim Nachladen', async () => {
		const user = await ready(3);
		const g1 = gruppe(1)!;
		await user.click(within(g1).getByRole('button'));
		expect(within(g1).queryAllByRole('link')).toHaveLength(4);
		await user.click(knopf()!);
		await waitFor(() => expect(document.querySelectorAll('tbody')).toHaveLength(6));
		expect(within(gruppe(1)!).queryAllByRole('link')).toHaveLength(4); // blieb aufgeklappt
	});

	it('sperrt den Button während des Ladens und zeigt einen Spinner', async () => {
		let fertig!: (v: unknown) => void;
		const user = await ready(3);
		getTermine.mockReturnValueOnce(new Promise((r) => (fertig = r)));
		await user.click(knopf()!);
		expect(knopf()).toBeDisabled();
		expect(knopf()!.querySelector('.spinner-border')).not.toBeNull();
		await user.click(knopf()!); // kein zweiter Aufruf
		expect(getTermine).toHaveBeenCalledTimes(2);
		fertig(await backend(30)(6));
		await waitFor(() => expect(knopf()).toBeEnabled());
	});

	it('blendet den Button aus, wenn es keine weiteren Termintage mehr gibt', async () => {
		getTermine.mockImplementation(backend(4));
		const user = await ready(3);
		expect(knopf()).toBeInTheDocument();
		await user.click(knopf()!);
		await waitFor(() => expect(document.querySelectorAll('tbody')).toHaveLength(4));
		expect(knopf()).toBeNull(); // 4 < angefragte 6 → nichts mehr da
	});

	it('zeigt gar keinen Button, wenn weniger Termintage vorhanden sind als angefordert', async () => {
		getTermine.mockImplementation(backend(2));
		await ready(5);
		expect(knopf()).toBeNull();
	});

	it('blendet den Button aus, wenn die Obergrenze von 50 Terminen erreicht ist', async () => {
		getTermine.mockImplementation(backend(200));
		const user = await ready(25);
		await user.click(knopf()!);
		await waitFor(() => expect(getTermine).toHaveBeenLastCalledWith(50));
		await waitFor(() => expect(knopf()).toBeNull());
	});

	it('begrenzt den letzten Schritt auf die Obergrenze und beschriftet ihn passend', async () => {
		getTermine.mockImplementation(backend(200));
		const user = await ready(20);
		await user.click(knopf()!);
		await waitFor(() => expect(getTermine).toHaveBeenLastCalledWith(40));
		expect(knopf()).toHaveTextContent('Nächste 10 Termintage anzeigen'); // 50 − 40
	});

	it('Singular: bei Konfiguration 1 steht „Nächsten Termintag anzeigen“', async () => {
		await ready(1);
		expect(knopf()).toHaveTextContent('Nächsten Termintag anzeigen');
	});

	it('meldet Fehler beim Nachladen per Toast, behält die Ansicht und den Button', async () => {
		const user = await ready(3);
		getTermine.mockRejectedValueOnce(new Error('boom'));
		await user.click(knopf()!);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		expect(document.querySelectorAll('tbody')).toHaveLength(3);
		expect(knopf()).toBeEnabled();
		await user.click(knopf()!); // erneuter Versuch klappt
		await waitFor(() => expect(document.querySelectorAll('tbody')).toHaveLength(6));
	});
});
