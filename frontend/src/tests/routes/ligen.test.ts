import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LigenPage from '../../routes/ligen/+page.svelte';
import { goto } from '$app/navigation';
import type { PublicLiga } from '$lib/api/public';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		listLigen: vi.fn(),
		listRegionen: vi.fn(() => Promise.resolve([])),
		listVereine: vi.fn(() => Promise.resolve([]))
	}
}));

import { publicApi } from '$lib/api/public';

const mockLigen: PublicLiga[] = [
	{
		id: 1,
		name: 'Bundesliga',
		discipline_name: 'Recurve',
		region_name: 'Deutschland',
		parent_league_id: null,
		logo_url: null
	},
	{
		id: 2,
		name: 'Landesliga',
		discipline_name: 'Recurve',
		region_name: 'Bayern',
		parent_league_id: 1,
		logo_url: null
	},
	{
		id: 3,
		name: 'Kreisliga',
		discipline_name: 'Recurve',
		region_name: 'München',
		parent_league_id: 2,
		logo_url: null
	}
];

describe('Ligen Page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(publicApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue(mockLigen);
	});

	it('shows loading spinner initially', () => {
		render(LigenPage);
		expect(screen.getByRole('status')).toBeInTheDocument();
	});

	it('shows top-level ligen after loading', async () => {
		render(LigenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText('Bundesliga')).toBeInTheDocument();
	});

	it('navigates into sub-ligen on click when children exist', async () => {
		const user = userEvent.setup();
		render(LigenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		await user.click(screen.getByRole('button', { name: /bundesliga/i }));
		expect(screen.getByText('Landesliga')).toBeInTheDocument();
	});

	it('navigates to liga detail page when leaf liga is clicked', async () => {
		const user = userEvent.setup();
		render(LigenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		await user.click(screen.getByRole('button', { name: /bundesliga/i }));
		await user.click(screen.getByRole('button', { name: /landesliga/i }));
		await user.click(screen.getByRole('button', { name: /kreisliga/i }));
		// Desktop (Split-View, Issue #218): Klick wählt die Liga fürs Detailpanel (?liga=3)
		const [url] = (goto as ReturnType<typeof vi.fn>).mock.calls.at(-1) as [URL];
		expect(url.searchParams.get('liga')).toBe('3');
	});

	it('shows empty state when no ligen available', async () => {
		(publicApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		render(LigenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText(/keine ligen/i)).toBeInTheDocument();
	});
});
