import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LigaDetailPage from '../../routes/ligen/[liga_id]/+page.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		listLigen: vi.fn(() => Promise.resolve([])),
		getLiga: vi.fn(),
		getTabelle: vi.fn(() => Promise.resolve({ tabelle: [], saison_label: '' })),
		getErgebnisse: vi.fn(() => Promise.resolve([])),
		getStatistiken: vi.fn(() => Promise.resolve([]))
	}
}));

// Mock DOMPurify (not available in happy-dom)
vi.mock('dompurify', () => ({
	default: { sanitize: (html: string) => html }
}));

import { publicApi } from '$lib/api/public';

const mockLiga = {
	id: 1,
	name: 'Bundesliga',
	region: 'Deutschland',
	region_id: 1,
	uebergeordnete_liga_id: null,
	uebergeordnete_liga_name: null,
	logo_url: null,
	saison_label: '2025/26',
	beschreibung: '',
	veranstaltungen: []
};

describe('Liga Detail Page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(publicApi.getLiga as ReturnType<typeof vi.fn>).mockResolvedValue(mockLiga);
	});

	it('shows loading spinner initially', () => {
		render(LigaDetailPage);
		expect(screen.getByRole('status')).toBeInTheDocument();
	});

	it('shows liga name as heading after loading', async () => {
		render(LigaDetailPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByRole('heading', { name: 'Bundesliga' })).toBeInTheDocument();
	});

	it('shows tab navigation', async () => {
		render(LigaDetailPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByRole('button', { name: /überblick/i })).toBeInTheDocument();
		expect(screen.getByRole('button', { name: /tabelle/i })).toBeInTheDocument();
	});
});
