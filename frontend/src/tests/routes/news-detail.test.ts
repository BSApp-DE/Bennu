import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import NewsDetailPage from '../../routes/news/[id]/+page.svelte';

const pageStore = vi.hoisted(() => ({ id: '7' }));

vi.mock('$app/stores', async () => {
	const { readable } = await import('svelte/store');
	return { page: readable({ params: pageStore, url: new URL('http://localhost/news/7') }) };
});
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/homepage', () => ({ homepageApi: { getNewsBeitrag: vi.fn() } }));
// DOMPurify ist in happy-dom nicht verfügbar; Stub entfernt <script> wie das Original
vi.mock('dompurify', () => ({
	default: { sanitize: vi.fn((html: string) => html.replace(/<script[\s\S]*?<\/script>/gi, '')) }
}));

import DOMPurify from 'dompurify';
import { homepageApi } from '$lib/api/homepage';
import { APIError } from '$lib/api/client';
import { toastFromError } from '$lib/stores/toast.svelte';

const beitrag = {
	id: 7,
	titel: 'Saisonstart',
	auszug: 'x',
	veroeffentlicht_am: '2026-10-01',
	bild_url: '/media/news/a.webp',
	text: '<p>Hallo Welt</p><script>window.__xss = 1</script>'
};

describe('News-Detail (/news/[id])', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		pageStore.id = '7';
		(homepageApi.getNewsBeitrag as ReturnType<typeof vi.fn>).mockResolvedValue(beitrag);
	});

	it('zeigt Spinner, dann Artikel mit Bild', async () => {
		render(NewsDetailPage);
		expect(screen.getByRole('status')).toBeInTheDocument();
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(homepageApi.getNewsBeitrag).toHaveBeenCalledWith(7);
		expect(screen.getByRole('heading', { name: 'Saisonstart', level: 1 })).toBeInTheDocument();
		expect(screen.getByAltText('Saisonstart')).toHaveAttribute('src', '/media/news/a.webp');
		expect(screen.getByText('Hallo Welt')).toBeInTheDocument();
	});

	it('rendert den Text ausschließlich über DOMPurify (kein <script>)', async () => {
		const { container } = render(NewsDetailPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(DOMPurify.sanitize).toHaveBeenCalledWith(beitrag.text);
		expect(container.querySelector('script')).toBeNull();
	});

	it('zeigt ohne Bild kein Bild-Element im Artikel', async () => {
		(homepageApi.getNewsBeitrag as ReturnType<typeof vi.fn>).mockResolvedValue({
			...beitrag,
			bild_url: null
		});
		render(NewsDetailPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.queryByRole('img')).not.toBeInTheDocument();
	});

	it('zeigt bei 404 eine freundliche Meldung mit Link zurück', async () => {
		(homepageApi.getNewsBeitrag as ReturnType<typeof vi.fn>).mockRejectedValue(
			new APIError(404, { detail: 'Not found' })
		);
		render(NewsDetailPage);
		await waitFor(() => expect(screen.getByText('Beitrag nicht gefunden')).toBeInTheDocument());
		expect(screen.getByRole('link', { name: /Zurück zu allen News/ })).toHaveAttribute(
			'href',
			'/news'
		);
		expect(toastFromError).not.toHaveBeenCalled();
	});

	it('zeigt bei ungültiger ID 404, ohne die API zu rufen', async () => {
		pageStore.id = 'abc';
		render(NewsDetailPage);
		await waitFor(() => expect(screen.getByText('Beitrag nicht gefunden')).toBeInTheDocument());
		expect(homepageApi.getNewsBeitrag).not.toHaveBeenCalled();
	});

	it('meldet andere Fehler per Toast', async () => {
		(homepageApi.getNewsBeitrag as ReturnType<typeof vi.fn>).mockRejectedValue(
			new APIError(500, {})
		);
		render(NewsDetailPage);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		expect(screen.queryByText('Beitrag nicht gefunden')).not.toBeInTheDocument();
	});
});
