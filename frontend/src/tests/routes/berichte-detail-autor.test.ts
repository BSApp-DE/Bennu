import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import BerichtDetailPage from '../../routes/berichte/[id]/+page.svelte';
import WidgetLigaBerichte from '../../lib/components/homepage/WidgetLigaBerichte.svelte';
import LigaBerichteTab from '../../lib/components/LigaBerichteTab.svelte';

const pageStore = vi.hoisted(() => ({ id: '11' }));

vi.mock('$app/stores', async () => {
	const { readable } = await import('svelte/store');
	return { page: readable({ params: pageStore, url: new URL('http://localhost/berichte/11') }) };
});
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/homepage', () => ({
	homepageApi: { getLigaBericht: vi.fn(), getLigaBerichte: vi.fn(), getAlleLigaBerichte: vi.fn() }
}));
vi.mock('dompurify', () => ({ default: { sanitize: (html: string) => html } }));

import { homepageApi } from '$lib/api/homepage';

const getBericht = homepageApi.getLigaBericht as ReturnType<typeof vi.fn>;

const bericht = {
	id: 11,
	title: 'Spannender Auftakt',
	excerpt: 'x',
	published_on: '2026-11-09',
	image_url: null,
	source: '',
	source_url: '',
	league_id: 1,
	league_name: 'Württembergliga',
	text: '<p>Hallo Welt</p>',
	author: 'Erika Muster'
};

describe('Bericht-Detail — Autor (Issue #157)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		getBericht.mockResolvedValue(bericht);
	});

	async function ready() {
		render(BerichtDetailPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
	}

	it('zeigt „Von <Autor>“ unter dem Titel', async () => {
		await ready();
		expect(document.getElementById('bericht-autor')?.textContent).toContain('Von Erika Muster');
	});

	it('zeigt bei Altberichten ohne Autor keine Autor-Zeile', async () => {
		getBericht.mockResolvedValue({ ...bericht, author: '' });
		await ready();
		expect(document.getElementById('bericht-autor')).toBeNull();
		expect(screen.queryByText(/Von /)).not.toBeInTheDocument();
	});

	it('zeigt den Autor als reinen Text (kein HTML)', async () => {
		getBericht.mockResolvedValue({ ...bericht, author: '<b>Max</b>' });
		await ready();
		expect(document.getElementById('bericht-autor')?.querySelector('b')).toBeNull();
		expect(document.getElementById('bericht-autor')?.textContent).toContain('<b>Max</b>');
	});
});

describe('Karten zeigen keinen Autor', () => {
	const item = {
		id: 11,
		title: 'Spannender Auftakt',
		excerpt: 'Auszug',
		published_on: '2026-11-09',
		image_url: null,
		source: '',
		league_id: 1,
		league_name: 'Württembergliga'
	};

	it('Startseiten-Widget', async () => {
		(homepageApi.getLigaBerichte as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ ...item, author: 'Erika Muster' }
		]);
		render(WidgetLigaBerichte);
		await screen.findByText('Spannender Auftakt');
		expect(screen.queryByText(/Erika Muster/)).not.toBeInTheDocument();
		expect(screen.queryByText(/Von /)).not.toBeInTheDocument();
	});

	it('Liga-Reiter', async () => {
		(homepageApi.getAlleLigaBerichte as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ ...item, author: 'Erika Muster' }
		]);
		render(LigaBerichteTab, { ligaId: 1 });
		await screen.findByText('Spannender Auftakt');
		expect(screen.queryByText(/Erika Muster/)).not.toBeInTheDocument();
	});
});
