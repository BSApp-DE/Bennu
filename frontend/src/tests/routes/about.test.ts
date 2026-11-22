import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import AboutPage from '../../routes/about/+page.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({ publicApi: { getAbout: vi.fn() } }));
// DOMPurify ist in happy-dom nicht verfügbar; Stub entfernt <script> wie das Original
vi.mock('dompurify', () => ({
	default: { sanitize: vi.fn((html: string) => html.replace(/<script[\s\S]*?<\/script>/gi, '')) }
}));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mock = publicApi.getAbout as ReturnType<typeof vi.fn>;

describe('About-Seite (/about)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
	});

	it('zeigt Spinner, dann die Einträge mit Jahr / Monat / Tag je nach display', async () => {
		mock.mockResolvedValue([
			{ id: 3, date: '2022-04-20', title: 'Tag-Eintrag', text: '<p>C</p>', display: 'day' },
			{ id: 2, date: '2021-06-10', title: 'Monat-Eintrag', text: '<p>B</p>', display: 'month' },
			{ id: 1, date: '2019-03-04', title: 'Jahr-Eintrag', text: '<p>A</p>', display: 'year' }
		]);
		render(AboutPage);
		expect(screen.getByRole('status')).toBeInTheDocument();
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByRole('heading', { name: 'Über uns', level: 1 })).toBeInTheDocument();
		expect(screen.getByRole('heading', { name: 'Jahr-Eintrag' })).toBeInTheDocument();
		expect(screen.getByText('2019')).toBeInTheDocument();
		expect(screen.getByText('Juni 2021')).toBeInTheDocument();
		expect(screen.getByText('20.04.2022')).toBeInTheDocument();
	});

	it('zeigt den Leerzustand', async () => {
		mock.mockResolvedValue([]);
		render(AboutPage);
		expect(await screen.findByText('Aktuell gibt es keine Einträge.')).toBeInTheDocument();
	});

	it('bereinigt den Text (kein Script)', async () => {
		mock.mockResolvedValue([
			{
				id: 1,
				date: '2020-01-01',
				title: 'X',
				text: '<p>Hallo</p><script>window.__xss = 1</script>',
				display: 'year'
			}
		]);
		const { container } = render(AboutPage);
		await screen.findByText('Hallo');
		expect(container.querySelector('script')).toBeNull();
	});

	it('meldet Ladefehler als Toast und zeigt den Leerzustand', async () => {
		mock.mockRejectedValue(new Error('boom'));
		render(AboutPage);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		expect(await screen.findByText('Aktuell gibt es keine Einträge.')).toBeInTheDocument();
	});
});
