import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LigaDetailPage from '../../routes/ligen/[liga_id]/+page.svelte';
import LigaBerichteTab from '../../lib/components/LigaBerichteTab.svelte';

const pageState = vi.hoisted(() => ({ tab: 'berichte' }));

vi.mock('$app/stores', async () => {
	const { readable } = await import('svelte/store');
	return {
		page: readable({
			get params() {
				return { liga_id: '1' };
			},
			get url() {
				return new URL(`http://localhost/ligen/1?tab=${pageState.tab}`);
			}
		})
	};
});
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		getLiga: vi.fn(),
		getTabelle: vi.fn(() => Promise.resolve({ tabelle: [], saison_label: '' })),
		getErgebnisse: vi.fn(() => Promise.resolve([])),
		getStatistiken: vi.fn(() => Promise.resolve([]))
	}
}));
vi.mock('$lib/api/homepage', () => ({ homepageApi: { getAlleLigaBerichte: vi.fn() } }));
vi.mock('dompurify', () => ({ default: { sanitize: (html: string) => html } }));

import { publicApi } from '$lib/api/public';
import { homepageApi } from '$lib/api/homepage';
import { toastFromError } from '$lib/stores/toast.svelte';

const getAlle = homepageApi.getAlleLigaBerichte as ReturnType<typeof vi.fn>;

const liga = {
	id: 1,
	name: 'Württembergliga',
	region_name: 'WSV',
	disziplin_name: 'Recurve',
	uebergeordnete_liga_id: null,
	uebergeordnete_liga_name: null,
	logo_url: null,
	beschreibung: '',
	dateien: [],
	aktuelle_veranstaltung: null,
	modus: 1
};

const berichte = [
	{
		id: 11,
		titel: 'Spannender Auftakt',
		auszug: 'a',
		veroeffentlicht_am: '2026-11-09',
		bild_url: null,
		quelle: '',
		liga_id: 1,
		liga_name: 'Württembergliga'
	}
];

describe('Liga-Hub — Reiter Berichte', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		pageState.tab = 'berichte';
		(publicApi.getLiga as ReturnType<typeof vi.fn>).mockResolvedValue(liga);
		getAlle.mockResolvedValue(berichte);
	});

	it('zeigt den Reiter „Berichte“ in der Tab-Leiste', async () => {
		pageState.tab = 'uebersicht';
		render(LigaDetailPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByRole('button', { name: /Berichte/ })).toBeInTheDocument();
	});

	it('lädt die Berichte erst beim Öffnen des Reiters', async () => {
		pageState.tab = 'uebersicht';
		render(LigaDetailPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(getAlle).not.toHaveBeenCalled();
	});

	it('zeigt im aktiven Reiter nur die Berichte dieser Liga (liga_id-Filter) mit Detail-Link', async () => {
		render(LigaDetailPage);
		expect(await screen.findByText('Spannender Auftakt')).toBeInTheDocument();
		expect(getAlle).toHaveBeenCalledWith(1);
		expect(screen.getByRole('link', { name: 'Spannender Auftakt' })).toHaveAttribute(
			'href',
			'/berichte/11'
		);
		expect(screen.getByRole('button', { name: /Berichte/ })).toHaveClass('active');
	});
});

describe('LigaBerichteTab', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		getAlle.mockResolvedValue(berichte);
	});

	it('blendet das Liga-Badge aus (Liga ist bereits der Kontext)', async () => {
		render(LigaBerichteTab, { ligaId: 1 });
		await screen.findByText('Spannender Auftakt');
		expect(screen.queryByText('Württembergliga')).not.toBeInTheDocument();
	});

	it('zeigt einen Leer-Zustand', async () => {
		getAlle.mockResolvedValue([]);
		render(LigaBerichteTab, { ligaId: 1 });
		expect(
			await screen.findByText('Zu dieser Liga gibt es noch keine Berichte.')
		).toBeInTheDocument();
	});

	it('meldet Ladefehler per Toast', async () => {
		getAlle.mockRejectedValue(new Error('boom'));
		render(LigaBerichteTab, { ligaId: 1 });
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
	});
});
