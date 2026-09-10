import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ChangelogPage from '../../routes/hilfe/changelog/+page.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		getVersion: vi.fn()
	}
}));

import { publicApi } from '$lib/api/public';

describe('Hilfe: Changelog-Seite (Issue #54)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
	});

	it('rendert den Changelog-Artikel', async () => {
		(publicApi.getVersion as ReturnType<typeof vi.fn>).mockResolvedValue({
			version: '42',
			build_date: '2026-09-10'
		});

		render(ChangelogPage);

		await waitFor(() => {
			expect(screen.getByRole('heading', { level: 1, name: 'Changelog' })).toBeInTheDocument();
		});
	});

	it('zeigt das Version-Banner nach dem Laden', async () => {
		(publicApi.getVersion as ReturnType<typeof vi.fn>).mockResolvedValue({
			version: '42',
			build_date: '2026-09-10'
		});

		render(ChangelogPage);

		await waitFor(() => {
			expect(screen.getByText(/Aktuell läuft: v42 \(2026-09-10\)/)).toBeInTheDocument();
		});
	});

	it('rendert Artikel weiterhin, wenn die Version-Abfrage fehlschlägt', async () => {
		(publicApi.getVersion as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('Netzwerkfehler'));

		render(ChangelogPage);

		await waitFor(() => {
			expect(screen.getByRole('heading', { level: 1, name: 'Changelog' })).toBeInTheDocument();
		});
		expect(screen.queryByText(/Aktuell läuft:/)).not.toBeInTheDocument();
	});
});
