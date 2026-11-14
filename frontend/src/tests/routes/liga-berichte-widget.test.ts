import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import HomePage from '../../routes/+page.svelte';
import WidgetLigaBerichte from '../../lib/components/homepage/WidgetLigaBerichte.svelte';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	isAuthenticated: false,
	user: null,
	hasPermission: vi.fn((_p: string) => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/homepage', () => ({
	homepageApi: { getConfig: vi.fn(), getLigaBerichte: vi.fn() }
}));

import { homepageApi } from '$lib/api/homepage';
import { toastFromError } from '$lib/stores/toast.svelte';

const getBerichte = homepageApi.getLigaBerichte as ReturnType<typeof vi.fn>;

const berichte = [
	{
		id: 11,
		titel: 'Spannender Auftakt',
		auszug: 'Kirchentellinsfurt gewinnt …',
		veroeffentlicht_am: '2026-11-09',
		bild_url: null,
		quelle: 'Schwäbische Zeitung',
		liga_id: 1,
		liga_name: 'Württembergliga'
	},
	{
		id: 10,
		titel: 'Vorschau',
		auszug: 'Am Sonntag …',
		veroeffentlicht_am: '2026-11-05',
		bild_url: '/media/liga_berichte/a.webp',
		quelle: '',
		liga_id: 2,
		liga_name: 'Badenliga'
	}
];

describe('WidgetLigaBerichte', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		getBerichte.mockResolvedValue(berichte);
	});

	it('lädt mit der konfigurierten Anzahl und zeigt Berichte mit Liga, Quelle und Detail-Link', async () => {
		render(WidgetLigaBerichte, { anzahl: 5 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(await screen.findByText('Spannender Auftakt')).toBeInTheDocument();
		expect(getBerichte).toHaveBeenCalledWith(5);
		expect(screen.getByText('Württembergliga')).toBeInTheDocument();
		expect(screen.getByText('Badenliga')).toBeInTheDocument();
		expect(screen.getByText(/Quelle: Schwäbische Zeitung/)).toBeInTheDocument();
		expect(screen.getByRole('link', { name: 'Spannender Auftakt' })).toHaveAttribute(
			'href',
			'/berichte/11'
		);
		expect(screen.getByAltText('Vorschau')).toHaveAttribute('src', '/media/liga_berichte/a.webp');
	});

	it('nutzt ohne Konfiguration den Default 3', async () => {
		render(WidgetLigaBerichte);
		await screen.findByText('Spannender Auftakt');
		expect(getBerichte).toHaveBeenCalledWith(3);
	});

	it('verlinkt „Alle lesen“ auf /berichte', async () => {
		render(WidgetLigaBerichte);
		const link = await screen.findByRole('link', { name: /Alle lesen/ });
		expect(link).toHaveAttribute('href', '/berichte');
	});

	it('zeigt einen Leer-Zustand ohne „Alle lesen“', async () => {
		getBerichte.mockResolvedValue([]);
		render(WidgetLigaBerichte);
		expect(await screen.findByText('Aktuell gibt es keine Berichte.')).toBeInTheDocument();
		expect(screen.queryByRole('link', { name: /Alle lesen/ })).not.toBeInTheDocument();
	});

	it('meldet Ladefehler per Toast', async () => {
		getBerichte.mockRejectedValue(new Error('boom'));
		render(WidgetLigaBerichte);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
	});

	it('zeigt keine Ersteller-/Bearbeiter-Angaben', async () => {
		render(WidgetLigaBerichte);
		await screen.findByText('Spannender Auftakt');
		expect(screen.queryByText(/bearbeitet/i)).not.toBeInTheDocument();
	});
});

describe('Startseite — Widget liga_berichte', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		getBerichte.mockResolvedValue(berichte);
	});

	it('rendert das Widget mit Überschrift und der konfigurierten Anzahl', async () => {
		(homepageApi.getConfig as ReturnType<typeof vi.fn>).mockResolvedValue({
			widgets: [{ id: 'b1', type: 'liga_berichte', anzahl: 4 }]
		});
		render(HomePage);
		expect(await screen.findByText('Spannender Auftakt')).toBeInTheDocument();
		expect(screen.getByText('Liga-Berichte')).toBeInTheDocument();
		expect(getBerichte).toHaveBeenCalledWith(4);
	});

	it('nutzt Default 3, wenn die Konfiguration keine Anzahl enthält', async () => {
		(homepageApi.getConfig as ReturnType<typeof vi.fn>).mockResolvedValue({
			widgets: [{ id: 'b1', type: 'liga_berichte' }]
		});
		render(HomePage);
		await screen.findByText('Spannender Auftakt');
		expect(getBerichte).toHaveBeenCalledWith(3);
	});
});
