import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ShooterPersonalBests from '$lib/components/ShooterPersonalBests.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({ publicApi: { getShooterPersonalBests: vi.fn() } }));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockGet = publicApi.getShooterPersonalBests as ReturnType<typeof vi.fn>;

const ctx = (over: Record<string, unknown> = {}) => ({
	league_id: 2,
	match_day_id: 10,
	match_day_number: 3,
	date: '2026-10-03',
	season: '2026/2027',
	opponent_name: 'SV Gast 2',
	match_id: 100,
	...over
});

function bests(over: Record<string, unknown> = {}) {
	return {
		event_id: 5,
		best_set: { ...ctx(), rings: 20, set_number: 2 },
		best_match: {
			...ctx({ match_id: 200, opponent_name: null }),
			average: 9.17,
			rings: 55,
			arrow_count: 6,
			pass_count: 3
		},
		...over
	};
}

describe('ShooterPersonalBests', () => {
	beforeEach(() => vi.clearAllMocks());

	it('shows spinner, then both cards with match links', async () => {
		mockGet.mockResolvedValue(bests());
		render(ShooterPersonalBests, { memberId: 7, eventId: 5 });
		expect(screen.getByRole('status')).toBeInTheDocument();
		expect(await screen.findByText('20 von 20 Ringen')).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(7, 5);
		expect(screen.getByText('Satz 2 · Tag 3')).toBeInTheDocument();
		expect(screen.getByText('9.17 je Pfeil')).toBeInTheDocument();
		expect(screen.getByText('55 Ringe · 6 Pfeile · 3 Sätze')).toBeInTheDocument();
		expect(screen.getByText('gegen SV Gast 2')).toBeInTheDocument();
		expect(screen.getAllByText('03.10.2026')).toHaveLength(2);
		expect(screen.queryByText(/Saison 2026/)).not.toBeInTheDocument();
		const links = screen.getAllByRole('link', { name: 'Zur Begegnung' });
		expect(links.map((l) => l.getAttribute('href'))).toEqual([
			'/ligen/2/match/100',
			'/ligen/2/match/200'
		]);
		expect(screen.getAllByText(/Ein Match endet nach 3–5 Sätzen/).length).toBeGreaterThan(0);
	});

	it('shows the season for all-seasons bests', async () => {
		mockGet.mockResolvedValue(bests({ event_id: null }));
		render(ShooterPersonalBests, { memberId: 7, eventId: null });
		expect(await screen.findAllByText(/Saison 2026\/2027/)).toHaveLength(2);
		expect(mockGet).toHaveBeenCalledWith(7, null);
	});

	it('shows a hint when there is no finished match', async () => {
		mockGet.mockResolvedValue(bests({ best_match: null }));
		render(ShooterPersonalBests, { memberId: 7, eventId: 5 });
		expect(await screen.findByText('Noch kein beendetes Match.')).toBeInTheDocument();
		expect(screen.getByText('20 von 20 Ringen')).toBeInTheDocument();
	});

	it('shows empty state without data', async () => {
		mockGet.mockResolvedValue(bests({ best_set: null, best_match: null }));
		render(ShooterPersonalBests, { memberId: 7, eventId: 5 });
		expect(await screen.findByText('Noch keine Pfeilwerte.')).toBeInTheDocument();
	});

	it('reloads when the season changes', async () => {
		mockGet.mockResolvedValue(bests());
		const { rerender } = render(ShooterPersonalBests, { memberId: 7, eventId: 5 });
		await screen.findByText('20 von 20 Ringen');
		await rerender({ memberId: 7, eventId: 6 });
		await waitFor(() => expect(mockGet).toHaveBeenCalledWith(7, 6));
		expect(mockGet).toHaveBeenCalledTimes(2);
	});

	it('reports errors via toast', async () => {
		const err = new Error('boom');
		mockGet.mockRejectedValue(err);
		render(ShooterPersonalBests, { memberId: 7, eventId: 5 });
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		expect(screen.getByText('Noch keine Pfeilwerte.')).toBeInTheDocument();
	});
});
