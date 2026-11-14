import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import BerichtDetailPage from '../../routes/berichte/[id]/+page.svelte';

const pageStore = vi.hoisted(() => ({ id: '11' }));

vi.mock('$app/stores', async () => {
	const { readable } = await import('svelte/store');
	return { page: readable({ params: pageStore, url: new URL('http://localhost/berichte/11') }) };
});
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/homepage', () => ({ homepageApi: { getLigaBericht: vi.fn() } }));
// DOMPurify ist in happy-dom nicht verfügbar; Stub entfernt <script> wie das Original
vi.mock('dompurify', () => ({
	default: { sanitize: vi.fn((html: string) => html.replace(/<script[\s\S]*?<\/script>/gi, '')) }
}));

import DOMPurify from 'dompurify';
import { homepageApi } from '$lib/api/homepage';
import { APIError } from '$lib/api/client';
import { toastFromError } from '$lib/stores/toast.svelte';

const getBericht = homepageApi.getLigaBericht as ReturnType<typeof vi.fn>;

const bericht = {
	id: 11,
	titel: 'Spannender Auftakt',
	auszug: 'x',
	veroeffentlicht_am: '2026-11-09',
	bild_url: '/media/liga_berichte/a.webp',
	quelle: 'Schwäbische Zeitung',
	quelle_url: 'https://example.org/artikel',
	liga_id: 1,
	liga_name: 'Württembergliga',
	text: '<p>Hallo Welt</p><script>window.__xss = 1</script>'
};

describe('Bericht-Detail (/berichte/[id])', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		pageStore.id = '11';
		getBericht.mockResolvedValue(bericht);
	});

	async function ready() {
		const view = render(BerichtDetailPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		return view;
	}

	it('zeigt Artikel mit Titel, Liga-Link, Datum und Quelle', async () => {
		await ready();
		expect(getBericht).toHaveBeenCalledWith(11);
		expect(
			screen.getByRole('heading', { name: 'Spannender Auftakt', level: 1 })
		).toBeInTheDocument();
		expect(screen.getByText('Hallo Welt')).toBeInTheDocument();
		expect(screen.getByRole('link', { name: 'Württembergliga' })).toHaveAttribute(
			'href',
			'/ligen/1?tab=berichte'
		);
		expect(screen.getByText(/Quelle: Schwäbische Zeitung/)).toBeInTheDocument();
	});

	it('rendert den Text ausschließlich über DOMPurify (kein <script>)', async () => {
		const { container } = await ready();
		expect(DOMPurify.sanitize).toHaveBeenCalledWith(bericht.text);
		expect(container.querySelector('script')).toBeNull();
	});

	it('begrenzt das Bild auf 300×300 px bei erhaltenem Seitenverhältnis', async () => {
		await ready();
		const img = screen.getByAltText('Spannender Auftakt');
		expect(img).toHaveAttribute('src', '/media/liga_berichte/a.webp');
		const style = img.getAttribute('style') ?? '';
		expect(style).toContain('max-width: 300px');
		expect(style).toContain('max-height: 300px');
		expect(style).toContain('width: auto');
		expect(style).toContain('height: auto');
	});

	it('öffnet den Link zum Original extern mit noopener noreferrer', async () => {
		await ready();
		const link = screen.getByRole('link', { name: /Zum Originalartikel/ });
		expect(link).toHaveAttribute('href', 'https://example.org/artikel');
		expect(link).toHaveAttribute('target', '_blank');
		expect(link.getAttribute('rel')).toContain('noopener');
		expect(link.getAttribute('rel')).toContain('noreferrer');
	});

	it.each(['javascript:alert(1)', 'data:text/html,x', 'ftp://example.org/x', ''])(
		'zeigt keinen Original-Link für %j',
		async (url) => {
			getBericht.mockResolvedValue({ ...bericht, quelle_url: url });
			await ready();
			expect(screen.queryByRole('link', { name: /Zum Originalartikel/ })).not.toBeInTheDocument();
			expect(document.querySelector('a[href^="javascript:"]')).toBeNull();
		}
	);

	it('zeigt ohne Quelle und Link keinen Quellenbereich, ohne Bild kein Bild', async () => {
		getBericht.mockResolvedValue({ ...bericht, quelle: '', quelle_url: '', bild_url: null });
		await ready();
		expect(document.getElementById('bericht-quelle')).toBeNull();
		expect(screen.queryByAltText('Spannender Auftakt')).not.toBeInTheDocument();
	});

	it('zeigt keine Ersteller-/Bearbeiter-Angaben', async () => {
		getBericht.mockResolvedValue({
			...bericht,
			erstellt_von_name: 'Erika',
			zuletzt_bearbeitet_von_name: 'Max'
		});
		await ready();
		expect(screen.queryByText(/Erika|Max|bearbeitet/)).not.toBeInTheDocument();
	});

	it('zeigt bei 404 den Nicht-gefunden-Zustand ohne Toast', async () => {
		getBericht.mockRejectedValue(new APIError(404, 'Not Found'));
		await ready();
		expect(screen.getByText('Bericht nicht gefunden')).toBeInTheDocument();
		expect(screen.getByRole('link', { name: /Zurück zu allen Berichten/ })).toHaveAttribute(
			'href',
			'/berichte'
		);
		expect(toastFromError).not.toHaveBeenCalled();
	});

	it('zeigt andere Fehler per Toast', async () => {
		getBericht.mockRejectedValue(new APIError(500, 'Server'));
		await ready();
		expect(toastFromError).toHaveBeenCalled();
	});

	it('behandelt ungültige IDs als nicht gefunden, ohne API-Call', async () => {
		pageStore.id = 'abc';
		await ready();
		expect(getBericht).not.toHaveBeenCalled();
		expect(screen.getByText('Bericht nicht gefunden')).toBeInTheDocument();
	});
});
