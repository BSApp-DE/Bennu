import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LigaDetail from '$lib/components/LigaDetail.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		getLiga: vi.fn(),
		getTabelle: vi.fn(() => Promise.resolve({ tabelle: [], saison_label: '' })),
		getErgebnisse: vi.fn(() => Promise.resolve([])),
		getStatistiken: vi.fn(() => Promise.resolve([]))
	}
}));
vi.mock('dompurify', () => ({ default: { sanitize: (html: string) => html } }));
import { publicApi } from '$lib/api/public';

function liga(id: number, name: string) {
	return {
		id,
		name,
		description: '',
		discipline_name: 'Recurve',
		region_name: 'Bayern',
		parent_league_id: 7,
		parent_league_name: 'Oberliga',
		logo_url: null,
		files: [],
		current_event: null,
		mode: 1
	};
}

const getLiga = publicApi.getLiga as ReturnType<typeof vi.fn>;

describe('LigaDetail', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		getLiga.mockImplementation((id: number) => Promise.resolve(liga(id, `Liga ${id}`)));
	});

	it('zeigt Spinner, dann den Ligennamen als h1', async () => {
		render(LigaDetail, { ligaId: 1, onTabChange: vi.fn() });
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(await screen.findByRole('heading', { level: 1, name: 'Liga 1' })).toBeInTheDocument();
	});

	it('ruft onTabChange beim Klick auf einen Reiter', async () => {
		const onTabChange = vi.fn();
		const user = userEvent.setup();
		render(LigaDetail, { ligaId: 1, onTabChange });
		await user.click(await screen.findByRole('button', { name: /ergebnisse/i }));
		expect(onTabChange).toHaveBeenCalledWith('ergebnisse');
	});

	it('lädt bei ligaId-Wechsel neu und zeigt keine alten Daten', async () => {
		const { rerender } = render(LigaDetail, { ligaId: 1, onTabChange: vi.fn() });
		await screen.findByRole('heading', { name: 'Liga 1' });
		await rerender({ ligaId: 2, onTabChange: vi.fn() });
		expect(await screen.findByRole('heading', { name: 'Liga 2' })).toBeInTheDocument();
		expect(screen.queryByRole('heading', { name: 'Liga 1' })).not.toBeInTheDocument();
		expect(getLiga).toHaveBeenCalledWith(2);
	});

	it('verwirft veraltete Antworten bei schnellem Wechsel', async () => {
		let resolveFirst: (v: unknown) => void = () => {};
		getLiga.mockImplementationOnce(() => new Promise((res) => (resolveFirst = res)));
		const { rerender } = render(LigaDetail, { ligaId: 1, onTabChange: vi.fn() });
		await rerender({ ligaId: 2, onTabChange: vi.fn() });
		await screen.findByRole('heading', { name: 'Liga 2' });
		resolveFirst(liga(1, 'Liga 1'));
		await new Promise((r) => setTimeout(r, 0));
		expect(screen.queryByRole('heading', { name: 'Liga 1' })).not.toBeInTheDocument();
		expect(screen.getByRole('heading', { name: 'Liga 2' })).toBeInTheDocument();
	});

	it('embedded: kein h1 und kein Breadcrumb, Elternliga als Button', async () => {
		const onSelectLiga = vi.fn();
		const user = userEvent.setup();
		render(LigaDetail, { ligaId: 1, onTabChange: vi.fn(), embedded: true, onSelectLiga });
		await screen.findByRole('heading', { level: 2, name: 'Liga 1' });
		expect(screen.queryByRole('heading', { level: 1 })).not.toBeInTheDocument();
		expect(screen.queryByRole('navigation', { name: 'breadcrumb' })).not.toBeInTheDocument();
		await user.click(screen.getByRole('button', { name: 'Oberliga' }));
		expect(onSelectLiga).toHaveBeenCalledWith(7);
	});

	it('nicht embedded: Breadcrumb und Elternliga-Link', async () => {
		render(LigaDetail, { ligaId: 1, onTabChange: vi.fn() });
		await screen.findByRole('heading', { level: 1, name: 'Liga 1' });
		expect(screen.getByRole('navigation', { name: 'breadcrumb' })).toBeInTheDocument();
		expect(screen.getByRole('link', { name: 'Oberliga' })).toHaveAttribute('href', '/ligen/7');
	});
});
