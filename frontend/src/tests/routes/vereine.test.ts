import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import VereineListPage from '../../routes/vereine/+page.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		listLigen: vi.fn(() => Promise.resolve([])),
		listRegionen: vi.fn(),
		listVereine: vi.fn()
	}
}));

import { publicApi } from '$lib/api/public';

const mockRegionen = [
	{ id: 1, name: 'Bayern', parent_id: null, logo_url: null },
	{ id: 2, name: 'München', parent_id: 1, logo_url: null }
];

const mockVereine = [
	{ id: 1, name: 'BSC München', region: 'München', region_id: 2, logo_url: null },
	{ id: 2, name: 'SV Bayern', region: 'Bayern', region_id: 1, logo_url: null }
];

describe('Vereine List Page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(publicApi.listRegionen as ReturnType<typeof vi.fn>).mockResolvedValue(mockRegionen);
		(publicApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue(mockVereine);
	});

	it('shows loading spinner initially', () => {
		render(VereineListPage);
		expect(screen.getByRole('status')).toBeInTheDocument();
	});

	it('shows regions after loading', async () => {
		render(VereineListPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText('Bayern')).toBeInTheDocument();
	});

	it('shows search input', async () => {
		render(VereineListPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByRole('searchbox')).toBeInTheDocument();
	});

	it('shows clubs when searching by name', async () => {
		const user = userEvent.setup();
		render(VereineListPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		await user.type(screen.getByRole('searchbox'), 'München');
		expect(screen.getByText('BSC München')).toBeInTheDocument();
	});
});
