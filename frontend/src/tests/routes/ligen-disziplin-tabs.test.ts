import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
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
vi.mock('$lib/api/public', () => ({
	publicApi: { listLigen: vi.fn() }
}));

import { publicApi } from '$lib/api/public';
import LigenPage from '../../routes/ligen/+page.svelte';

function liga(
	id: number,
	name: string,
	disziplin: string,
	parent: number | null = null
): PublicLiga {
	return {
		id,
		name,
		disziplin_name: disziplin,
		region_name: 'Region',
		uebergeordnete_liga_id: parent,
		logo_url: null
	};
}

const ligen: PublicLiga[] = [
	liga(1, 'Landesliga Nord Recurve', 'Recurve'),
	liga(2, 'Landesliga Nord Compound', 'Compound'),
	liga(3, 'Landesliga Sued Blank', 'Blankbogen'),
	liga(4, 'Sommerliga', 'Recurve Sommer'),
	liga(5, 'Bezirksliga Compound', 'Compound', 2)
];

describe('Ligen Page – Disziplin-Tabs', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		pageStore.setUrl('http://localhost/ligen');
		(publicApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue(ligen);
	});

	async function load() {
		render(LigenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
	}

	it('rendert einen Tab je Disziplin der Root-Ligen', async () => {
		await load();
		for (const n of ['Blankbogen', 'Compound', 'Recurve', 'Recurve Sommer']) {
			expect(screen.getByRole('button', { name: n })).toBeInTheDocument();
		}
	});

	it('sortiert Tabs: Recurve, Compound, Blankbogen, Recurve Sommer, Rest alphabetisch', async () => {
		(publicApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			liga(1, 'L1', 'Langbogen'),
			liga(2, 'L2', 'Recurve Sommer'),
			liga(3, 'L3', 'Instinktivbogen'),
			liga(4, 'L4', 'Blankbogen'),
			liga(5, 'L5', 'compound'),
			liga(6, 'L6', 'Recurve')
		]);
		await load();
		const labels = screen.getAllByRole('button').map((b) => b.textContent?.trim());
		const tabs = labels.filter((t) =>
			[
				'Recurve',
				'compound',
				'Blankbogen',
				'Recurve Sommer',
				'Instinktivbogen',
				'Langbogen'
			].includes(t ?? '')
		);
		expect(tabs).toEqual([
			'Recurve',
			'compound',
			'Blankbogen',
			'Recurve Sommer',
			'Instinktivbogen',
			'Langbogen'
		]);
	});

	it('wählt ohne Query-Param Recurve (nicht Recurve Sommer) vor', async () => {
		await load();
		expect(screen.getByText('Landesliga Nord Recurve')).toBeInTheDocument();
		expect(screen.queryByText('Landesliga Nord Compound')).not.toBeInTheDocument();
		expect(screen.queryByText('Sommerliga')).not.toBeInTheDocument();
		expect(screen.getByRole('button', { name: 'Recurve' })).toHaveClass('active');
		expect(screen.getByRole('button', { name: 'Recurve Sommer' })).not.toHaveClass('active');
	});

	it('findet Recurve case-insensitive in den Daten', async () => {
		(publicApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			liga(1, 'A-Liga', 'RECURVE'),
			liga(2, 'B-Liga', 'Compound')
		]);
		await load();
		expect(screen.getByText('A-Liga')).toBeInTheDocument();
		expect(screen.queryByText('B-Liga')).not.toBeInTheDocument();
	});

	it('beachtet ?disziplin= case-insensitive', async () => {
		pageStore.setUrl('http://localhost/ligen?disziplin=compound');
		await load();
		expect(screen.getByText('Landesliga Nord Compound')).toBeInTheDocument();
		expect(screen.queryByText('Landesliga Nord Recurve')).not.toBeInTheDocument();
		expect(screen.getByRole('button', { name: 'Compound' })).toHaveClass('active');
	});

	it('fällt bei unbekanntem Param auf Recurve zurück', async () => {
		pageStore.setUrl('http://localhost/ligen?disziplin=Unbekannt');
		await load();
		expect(screen.getByText('Landesliga Nord Recurve')).toBeInTheDocument();
	});

	it('fällt ohne Recurve auf den ersten Tab zurück', async () => {
		(publicApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			liga(1, 'Comp-Liga', 'Compound'),
			liga(2, 'Blank-Liga', 'Blankbogen')
		]);
		await load();
		expect(screen.getByText('Comp-Liga')).toBeInTheDocument();
		expect(screen.queryByText('Blank-Liga')).not.toBeInTheDocument();
	});

	it('Tab-Klick schreibt Query-Param per replaceState und setzt den Pfad zurück', async () => {
		await load();
		await userEvent.click(screen.getByRole('button', { name: 'Compound' }));
		expect(gotoMock).toHaveBeenCalledTimes(1);
		const [url, opts] = gotoMock.mock.calls[0];
		expect((url as URL).searchParams.get('disziplin')).toBe('Compound');
		expect(opts).toMatchObject({ replaceState: true, keepFocus: true, noScroll: true });
	});

	it('Tab-Wechsel klappt geöffnete Unterligen wieder zu', async () => {
		pageStore.setUrl('http://localhost/ligen?disziplin=Compound');
		await load();
		await userEvent.click(screen.getByText('Landesliga Nord Compound'));
		expect(screen.getByText('Bezirksliga Compound')).toBeInTheDocument();
		await userEvent.click(screen.getByRole('button', { name: 'Blankbogen' }));
		pageStore.setUrl('http://localhost/ligen?disziplin=Blankbogen');
		await waitFor(() => expect(screen.queryByText('Bezirksliga Compound')).not.toBeInTheDocument());
	});

	it('blendet die Tab-Leiste bei nur einer Disziplin aus', async () => {
		(publicApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			liga(1, 'Nur-Liga', 'Recurve')
		]);
		await load();
		expect(screen.getByText('Nur-Liga')).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: 'Recurve' })).not.toBeInTheDocument();
	});

	it('Suche durchsucht alle Ligen und blendet die Tabs aus', async () => {
		await load();
		await userEvent.type(screen.getByRole('searchbox'), 'Sommerliga');
		expect(screen.getByText('Sommerliga')).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: 'Compound' })).not.toBeInTheDocument();
	});
});
