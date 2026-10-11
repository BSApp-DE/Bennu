import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import NewsPage from '../../routes/news/+page.svelte';
import WidgetNews from '../../lib/components/homepage/WidgetNews.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/homepage', () => ({
	homepageApi: { getNews: vi.fn(), getAlleNews: vi.fn() }
}));

import { homepageApi } from '$lib/api/homepage';
import { toastFromError } from '$lib/stores/toast.svelte';

const mit = {
	id: 1,
	titel: 'Saisonstart',
	auszug: 'Die neue Saison beginnt.',
	veroeffentlicht_am: '2026-10-01',
	bild_url: '/media/news/a.webp'
};
const ohne = { ...mit, id: 2, titel: 'Ohne Bild', bild_url: null };

describe('WidgetNews', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(homepageApi.getNews as ReturnType<typeof vi.fn>).mockResolvedValue([mit, ohne]);
	});

	it('lädt die konfigurierte Anzahl und zeigt Liste + Link auf alle News', async () => {
		render(WidgetNews, { anzahl: 5 });
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(homepageApi.getNews).toHaveBeenCalledWith(5);
		expect(screen.getByRole('link', { name: 'Saisonstart' })).toHaveAttribute('href', '/news/1');
		expect(screen.getAllByText('Die neue Saison beginnt.')).toHaveLength(2);
		expect(screen.getByRole('link', { name: /Alle News anzeigen/ })).toHaveAttribute(
			'href',
			'/news'
		);
	});

	it('zeigt das Bild bzw. das Logo als Fallback ohne Bild', async () => {
		render(WidgetNews);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByAltText('Saisonstart')).toHaveAttribute('src', '/media/news/a.webp');
		expect(screen.getByAltText('Platzhalter-Logo')).toBeInTheDocument();
	});

	it('zeigt einen Hinweis ohne Beiträge, ohne Link und ohne Fehler', async () => {
		(homepageApi.getNews as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		render(WidgetNews);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText('Aktuell gibt es keine News.')).toBeInTheDocument();
		expect(screen.queryByRole('link', { name: /Alle News anzeigen/ })).not.toBeInTheDocument();
	});

	it('meldet Ladefehler per Toast', async () => {
		(homepageApi.getNews as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('x'));
		render(WidgetNews);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
	});
});

describe('News-Übersicht (/news)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(homepageApi.getAlleNews as ReturnType<typeof vi.fn>).mockResolvedValue([mit, ohne]);
	});

	it('zeigt zunächst einen Spinner', () => {
		render(NewsPage);
		expect(screen.getByRole('status')).toBeInTheDocument();
	});

	it('listet alle Beiträge', async () => {
		render(NewsPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByRole('heading', { name: 'News', level: 1 })).toBeInTheDocument();
		expect(screen.getByRole('link', { name: 'Saisonstart' })).toBeInTheDocument();
		expect(screen.getByRole('link', { name: 'Ohne Bild' })).toBeInTheDocument();
	});

	it('zeigt den leeren Zustand', async () => {
		(homepageApi.getAlleNews as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		render(NewsPage);
		await waitFor(() =>
			expect(screen.getByText('Aktuell gibt es keine News.')).toBeInTheDocument()
		);
	});

	it('meldet Ladefehler per Toast', async () => {
		(homepageApi.getAlleNews as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('x'));
		render(NewsPage);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		expect(screen.queryByRole('status')).not.toBeInTheDocument();
	});
});
