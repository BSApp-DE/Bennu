import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import BerichtePage from '../../routes/berichte/+page.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/homepage', () => ({ homepageApi: { getAlleLigaBerichte: vi.fn() } }));

import { homepageApi } from '$lib/api/homepage';
import { toastFromError } from '$lib/stores/toast.svelte';

const getAlle = homepageApi.getAlleLigaBerichte as ReturnType<typeof vi.fn>;

const berichte = [
	{
		id: 11,
		title: 'Spannender Auftakt',
		excerpt: 'a',
		published_on: '2026-11-09',
		image_url: null,
		source: 'Schwäbische Zeitung',
		league_id: 1,
		league_name: 'Württembergliga'
	},
	{
		id: 10,
		title: 'Vorschau',
		excerpt: 'b',
		published_on: '2026-11-05',
		image_url: null,
		source: '',
		league_id: 2,
		league_name: 'Badenliga'
	}
];

describe('Berichte (/berichte)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		getAlle.mockResolvedValue(berichte);
	});

	it('zeigt Spinner, dann alle Berichte mit Liga-Name — ohne Login-Abhängigkeit', async () => {
		render(BerichtePage);
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(await screen.findByText('Spannender Auftakt')).toBeInTheDocument();
		expect(getAlle).toHaveBeenCalledWith();
		expect(screen.getByRole('heading', { name: 'Berichte', level: 1 })).toBeInTheDocument();
		expect(screen.getByText('Württembergliga')).toBeInTheDocument();
		expect(screen.getByText('Badenliga')).toBeInTheDocument();
		expect(screen.getByRole('link', { name: 'Vorschau' })).toHaveAttribute('href', '/berichte/10');
	});

	it('behält die Reihenfolge der API (neueste zuerst)', async () => {
		render(BerichtePage);
		await screen.findByText('Spannender Auftakt');
		const links = screen
			.getAllByRole('link')
			.map((a) => a.textContent?.trim())
			.filter((t) => t === 'Spannender Auftakt' || t === 'Vorschau');
		expect(links).toEqual(['Spannender Auftakt', 'Vorschau']);
	});

	it('zeigt einen Leer-Zustand', async () => {
		getAlle.mockResolvedValue([]);
		render(BerichtePage);
		expect(await screen.findByText('Aktuell gibt es keine Berichte.')).toBeInTheDocument();
	});

	it('meldet Ladefehler per Toast und beendet den Spinner', async () => {
		getAlle.mockRejectedValue(new Error('boom'));
		render(BerichtePage);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
	});
});
