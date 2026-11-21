import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import type { PublicLiga } from '$lib/api/public';

const { pageStore, gotoMock } = vi.hoisted(() => {
	let value = { url: new URL('http://localhost/ligen') };
	const subs = new Set<(v: typeof value) => void>();
	return {
		pageStore: {
			subscribe(fn: (v: typeof value) => void) {
				fn(value);
				subs.add(fn);
				return () => subs.delete(fn);
			},
			setUrl(u: string) {
				value = { url: new URL(u) };
				subs.forEach((fn) => fn(value));
			}
		},
		gotoMock: vi.fn()
	};
});

vi.mock('$app/stores', () => ({ page: pageStore }));
vi.mock('$app/navigation', () => ({ goto: gotoMock }));
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('dompurify', () => ({ default: { sanitize: (html: string) => html } }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		listLigen: vi.fn(),
		getLiga: vi.fn(),
		getTabelle: vi.fn(() => Promise.resolve({ tabelle: [], saison_label: '' })),
		getErgebnisse: vi.fn(() => Promise.resolve([])),
		getStatistiken: vi.fn(() => Promise.resolve([]))
	}
}));

import { publicApi } from '$lib/api/public';
import LigenPage from '../../routes/ligen/+page.svelte';

function liga(id: number, name: string, parent: number | null = null): PublicLiga {
	return {
		id,
		name,
		discipline_name: 'Recurve',
		region_name: 'Region ' + id,
		parent_league_id: parent,
		logo_url: null
	};
}

const ligen = [
	liga(1, 'Badenliga'),
	liga(2, 'Württembergliga'),
	liga(3, 'Landesoberliga Nord', 2),
	liga(4, 'Landesliga A', 3),
	liga(5, 'Badenliga Süd', 1)
];

function setDesktop(matches: boolean) {
	window.matchMedia = vi.fn((query: string) => ({
		matches,
		media: query,
		addEventListener: vi.fn(),
		removeEventListener: vi.fn()
	})) as unknown as typeof window.matchMedia;
}

const originalMatchMedia = window.matchMedia;

function chevron(name: string): HTMLElement {
	const item = screen
		.getAllByRole('treeitem')
		.find((el) => el.querySelector('[data-tree-main]')?.textContent?.trim() === name);
	return item!.querySelector('button.chevron')!;
}

async function load() {
	render(LigenPage);
	await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
}

describe('Ligen Page – Baum & Split-View', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		localStorage.clear();
		pageStore.setUrl('http://localhost/ligen');
		(publicApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue(ligen);
		(publicApi.getLiga as ReturnType<typeof vi.fn>).mockImplementation((id: number) =>
			Promise.resolve({
				id,
				name: ligen.find((l) => l.id === id)!.name,
				description: '',
				discipline_name: 'Recurve',
				region_name: 'R',
				parent_league_id: null,
				parent_league_name: null,
				logo_url: null,
				files: [],
				current_event: null,
				mode: 1
			})
		);
	});

	afterEach(() => {
		window.matchMedia = originalMatchMedia;
	});

	describe('Desktop', () => {
		beforeEach(() => setDesktop(true));

		it('zeigt den Platzhalter ohne Auswahl und lädt keine Details', async () => {
			await load();
			expect(screen.getByText('Liga auswählen')).toBeInTheDocument();
			expect(publicApi.getLiga).not.toHaveBeenCalled();
		});

		it('hat einen Baum mit ARIA-Rollen und je Zeile einen Details-Link', async () => {
			await load();
			const tree = screen.getByRole('tree');
			expect(within(tree).getAllByRole('treeitem')).toHaveLength(2);
			const link = screen.getByRole('link', { name: /Details: Badenliga/ });
			expect(link).toHaveAttribute('href', '/ligen/1');
		});

		it('Chevron klappt auf/zu und setzt aria-expanded', async () => {
			const user = userEvent.setup();
			await load();
			const item = () => screen.getByRole('treeitem', { name: /Württembergliga/ });
			expect(item()).toHaveAttribute('aria-expanded', 'false');
			await user.click(within(item()).getByRole('button', { name: 'Aufklappen' }));
			expect(screen.getByText('Landesoberliga Nord')).toBeInTheDocument();
			expect(item()).toHaveAttribute('aria-expanded', 'true');
			await user.click(within(item()).getByRole('button', { name: 'Zuklappen' }));
			expect(screen.queryByText('Landesoberliga Nord')).not.toBeInTheDocument();
		});

		it('Akkordeon: Aufklappen eines anderen Zweigs schließt den alten', async () => {
			const user = userEvent.setup();
			await load();
			await user.click(chevron('Württembergliga'));
			await user.click(chevron('Landesoberliga Nord'));
			expect(screen.getByText('Landesliga A')).toBeInTheDocument();
			await user.click(chevron('Badenliga'));
			expect(screen.getByText('Badenliga Süd')).toBeInTheDocument();
			expect(screen.queryByText('Landesoberliga Nord')).not.toBeInTheDocument();
			expect(screen.queryByText('Landesliga A')).not.toBeInTheDocument();
		});

		it('Zuklappen schließt auch die Unterligen', async () => {
			const user = userEvent.setup();
			pageStore.setUrl('http://localhost/ligen?liga=4');
			await load();
			expect(screen.getByRole('treeitem', { name: /Landesliga A/ })).toBeInTheDocument();
			await user.click(chevron('Württembergliga'));
			expect(
				screen.queryByRole('treeitem', { name: /Landesoberliga Nord/ })
			).not.toBeInTheDocument();
			await user.click(chevron('Württembergliga'));
			expect(screen.getByRole('treeitem', { name: /Landesoberliga Nord/ })).toBeInTheDocument();
			expect(screen.queryByRole('treeitem', { name: /Landesliga A/ })).not.toBeInTheDocument();
		});

		it('Zeilenklick wählt die Liga (?liga=) und klappt Unterligen auf', async () => {
			const user = userEvent.setup();
			await load();
			await user.click(screen.getByRole('button', { name: 'Württembergliga' }));
			const url = gotoMock.mock.calls.at(-1)![0] as URL;
			expect(url.searchParams.get('liga')).toBe('2');
			expect(screen.getByText('Landesoberliga Nord')).toBeInTheDocument();
		});

		it('Deep-Link ?liga=&tab= zeigt das Panel, klappt die Eltern auf und markiert die Zeile', async () => {
			pageStore.setUrl('http://localhost/ligen?liga=4&tab=tabelle');
			await load();
			expect(
				await screen.findByRole('heading', { level: 2, name: 'Landesliga A' })
			).toBeInTheDocument();
			expect(publicApi.getLiga).toHaveBeenCalledWith(4);
			expect(screen.getByRole('treeitem', { name: /Landesliga A/ })).toHaveAttribute(
				'aria-selected',
				'true'
			);
			expect(screen.queryByText('Liga auswählen')).not.toBeInTheDocument();
			expect(screen.getByRole('navigation', { name: 'breadcrumb' })).toHaveTextContent(
				'Alle Ligen'
			);
		});

		it('Tab-Wechsel im Panel schreibt ?tab=', async () => {
			const user = userEvent.setup();
			pageStore.setUrl('http://localhost/ligen?liga=1');
			await load();
			await user.click(await screen.findByRole('button', { name: /ergebnisse/i }));
			const url = gotoMock.mock.calls.at(-1)![0] as URL;
			expect(url.searchParams.get('tab')).toBe('ergebnisse');
			expect(url.searchParams.get('liga')).toBe('1');
		});

		it('Sidebar-Toggle klappt zur Leiste ein und merkt sich den Zustand', async () => {
			const user = userEvent.setup();
			await load();
			await user.click(screen.getByRole('button', { name: 'Navigation einklappen' }));
			expect(screen.queryByRole('tree')).not.toBeInTheDocument();
			expect(localStorage.getItem('ligen.sidebarCollapsed')).toBe('1');
			await user.click(screen.getByRole('button', { name: 'Navigation ausklappen' }));
			expect(screen.getByRole('tree')).toBeInTheDocument();
			expect(localStorage.getItem('ligen.sidebarCollapsed')).toBe('0');
		});

		it('startet eingeklappt, wenn localStorage das so vorgibt', async () => {
			localStorage.setItem('ligen.sidebarCollapsed', '1');
			await load();
			expect(screen.queryByRole('tree')).not.toBeInTheDocument();
			expect(screen.getByRole('button', { name: 'Navigation ausklappen' })).toBeInTheDocument();
		});

		it('funktioniert, wenn localStorage nicht verfügbar ist', async () => {
			const user = userEvent.setup();
			const spy = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
				throw new Error('blocked');
			});
			const spySet = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
				throw new Error('blocked');
			});
			await load();
			expect(screen.getByRole('tree')).toBeInTheDocument();
			await user.click(screen.getByRole('button', { name: 'Navigation einklappen' }));
			expect(screen.queryByRole('tree')).not.toBeInTheDocument();
			spy.mockRestore();
			spySet.mockRestore();
		});

		it('Suchtreffer wählen die Liga und leeren die Suche', async () => {
			const user = userEvent.setup();
			await load();
			await user.type(screen.getByRole('searchbox'), 'Landesliga');
			await user.click(screen.getByRole('button', { name: /Landesliga A/ }));
			const url = gotoMock.mock.calls.at(-1)![0] as URL;
			expect(url.searchParams.get('liga')).toBe('4');
			expect(screen.getByRole('searchbox')).toHaveValue('');
		});

		it('Pfeiltasten: → klappt auf, ↓ springt zur nächsten Zeile', async () => {
			const user = userEvent.setup();
			await load();
			const main = screen.getByRole('button', { name: 'Württembergliga' });
			main.focus();
			await user.keyboard('{ArrowRight}');
			expect(screen.getByText('Landesoberliga Nord')).toBeInTheDocument();
			await user.keyboard('{ArrowDown}');
			expect(screen.getByRole('button', { name: 'Landesoberliga Nord' })).toHaveFocus();
		});
	});

	describe('Mobil', () => {
		beforeEach(() => setDesktop(false));

		it('zeigt kein Detailpanel und keinen Sidebar-Toggle', async () => {
			await load();
			expect(screen.queryByText('Liga auswählen')).not.toBeInTheDocument();
			expect(screen.queryByRole('button', { name: /Navigation/ })).not.toBeInTheDocument();
		});

		it('Zeile mit Unterligen klappt nur auf, Blattliga öffnet die Detailseite', async () => {
			const user = userEvent.setup();
			await load();
			await user.click(screen.getByRole('button', { name: 'Württembergliga' }));
			expect(gotoMock).not.toHaveBeenCalled();
			await user.click(screen.getByRole('button', { name: 'Landesoberliga Nord' }));
			await user.click(screen.getByRole('button', { name: 'Landesliga A' }));
			expect(gotoMock).toHaveBeenCalledWith('/ligen/4');
		});
	});
});
