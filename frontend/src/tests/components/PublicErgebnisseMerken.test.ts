import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';

const { gotoMock, urlRef } = vi.hoisted(() => ({
	gotoMock: vi.fn(),
	urlRef: { value: 'http://localhost/ligen/1?tab=ergebnisse' }
}));

vi.mock('$app/navigation', () => ({ goto: gotoMock }));
vi.mock('$app/stores', () => ({
	page: {
		subscribe(fn: (v: { url: URL }) => void) {
			return readable({ url: new URL(urlRef.value) }).subscribe(fn);
		}
	}
}));
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/pdf/publicPrint', () => ({ downloadErgebnislistePdf: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		listVeranstaltungen: vi.fn(),
		listWettkampftage: vi.fn(),
		getErgebnisse: vi.fn()
	}
}));

import { publicApi } from '$lib/api/public';
import PublicErgebnisse from '$lib/components/PublicErgebnisse.svelte';

const tage = [
	{ id: 100, day_number: 1, date: '2025-09-01' },
	{ id: 101, day_number: 2, date: '2025-09-08' }
];

async function load() {
	render(PublicErgebnisse, { ligaId: 1 });
	await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
}

describe('PublicErgebnisse – Auswahl merken', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		urlRef.value = 'http://localhost/ligen/1?tab=ergebnisse';
		(publicApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 10, sport_year: 2025, phase: 2 }
		]);
		(publicApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue(tage);
		(publicApi.getErgebnisse as ReturnType<typeof vi.fn>).mockResolvedValue([]);
	});

	it('schreibt den gewählten Wettkampftag per replaceState in die URL', async () => {
		await load();
		await userEvent.click(screen.getByRole('button', { name: /2/ }));
		const [url, opts] = gotoMock.mock.calls.at(-1)!;
		expect((url as URL).searchParams.get('va')).toBe('10');
		expect((url as URL).searchParams.get('tag')).toBe('101');
		expect((url as URL).searchParams.get('tab')).toBe('ergebnisse');
		expect(opts).toMatchObject({ replaceState: true, keepFocus: true, noScroll: true });
	});

	it('stellt den Wettkampftag aus der URL wieder her', async () => {
		urlRef.value = 'http://localhost/ligen/1?tab=ergebnisse&va=10&tag=101';
		await load();
		expect(publicApi.getErgebnisse).toHaveBeenCalledWith(101);
		expect(publicApi.getErgebnisse).not.toHaveBeenCalledWith(100);
	});

	it('fällt bei unbekanntem Tag auf den ersten Wettkampftag zurück', async () => {
		urlRef.value = 'http://localhost/ligen/1?tab=ergebnisse&va=10&tag=999';
		await load();
		expect(publicApi.getErgebnisse).toHaveBeenCalledWith(100);
	});

	it('ignoriert eine fremde Veranstaltung (anderer Liga) und nimmt die laufende', async () => {
		urlRef.value = 'http://localhost/ligen/1?tab=ergebnisse&va=77&tag=101';
		await load();
		expect(publicApi.getErgebnisse).toHaveBeenCalledWith(100);
	});
});
