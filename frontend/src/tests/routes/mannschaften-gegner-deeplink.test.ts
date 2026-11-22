import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi } from 'vitest';
import Page from '../../routes/mannschaften/[id]/+page.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$app/stores', async () => {
	const { readable } = await import('svelte/store');
	return {
		page: readable({
			params: { id: '3' },
			url: new URL('http://localhost/mannschaften/3?gegner=4')
		})
	};
});
vi.mock('$lib/api/public', () => ({
	publicApi: {
		getMannschaftDetail: vi.fn(),
		getTeamRecord: vi.fn(),
		listMannschaften: vi.fn(),
		getTeamComparison: vi.fn(),
		getTeamForecast: vi.fn(() => new Promise(() => {}))
	}
}));

import { publicApi } from '$lib/api/public';

describe('Mannschaftsseite — Deep-Link ?gegner=', () => {
	it('opens the comparison tab with the opponent preselected', async () => {
		(publicApi.getMannschaftDetail as ReturnType<typeof vi.fn>).mockResolvedValue({
			id: 3,
			name: 'BSC 1',
			number: 1,
			description: '',
			photo_url: null,
			club: { id: 1, name: 'BSC' },
			event: { id: 5, league_id: 2, league_name: 'Liga A', season: '2025/2026' },
			members: []
		});
		(publicApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 3, name: 'BSC 1' },
			{ id: 4, name: 'SV Gast 2' }
		]);
		(publicApi.getTeamComparison as ReturnType<typeof vi.fn>).mockResolvedValue({
			team: { id: 3, name: 'BSC' },
			opponent: { id: 4, name: 'SV Gast 2' },
			wins: 0,
			draws: 0,
			losses: 0,
			set_points_for: 0,
			set_points_against: 0,
			encounters: []
		});
		render(Page);
		await waitFor(() => expect(publicApi.getTeamComparison).toHaveBeenCalledWith(3, 4));
		expect(screen.getByRole('button', { name: 'Direkter Vergleich' })).toHaveClass('active');
		expect(publicApi.getTeamRecord).not.toHaveBeenCalled();
	});
});
