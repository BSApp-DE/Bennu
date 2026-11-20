import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import MatchSatzchance from '$lib/components/MatchSatzchance.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({ publicApi: { getMatchSatzchance: vi.fn() } }));

import { publicApi } from '$lib/api/public';
import { toastFromError } from '$lib/stores/toast.svelte';

const mockGet = publicApi.getMatchSatzchance as ReturnType<typeof vi.fn>;

const data = (over: Record<string, unknown> = {}) => ({
	match_id: 7,
	running: true,
	set_number: 3,
	home: { total: 38, remaining_arrows: 2 },
	away: { total: 35, remaining_arrows: 3 },
	chances: { home_win: 55.5, draw: 14.5, away_win: 30.0 },
	data_basis: 'shooters',
	...over
});

const props = { matchId: 7, homeName: 'BSC', awayName: 'SV Gast' };

function setVisibility(state: 'visible' | 'hidden') {
	Object.defineProperty(document, 'visibilityState', { value: state, configurable: true });
	document.dispatchEvent(new Event('visibilitychange'));
}

describe('MatchSatzchance', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true });
		mockGet.mockResolvedValue(data());
	});
	afterEach(() => {
		vi.useRealTimers();
	});

	it('shows score, chances as text and the estimate note', async () => {
		render(MatchSatzchance, props);
		expect(await screen.findByText('Aktueller Satz 3')).toBeInTheDocument();
		expect(screen.getByText(/BSC: 38 Ringe, noch 2 Pfeile/)).toBeInTheDocument();
		expect(screen.getByText(/SV Gast: 35 Ringe, noch 3 Pfeile/)).toBeInTheDocument();
		expect(screen.getByText(/Satzgewinn BSC 55,5 %/)).toBeInTheDocument();
		expect(screen.getByText(/Unentschieden \(1:1\) 14,5 %/)).toBeInTheDocument();
		expect(screen.getByText(/Satzgewinn SV Gast 30,0 %/)).toBeInTheDocument();
		expect(screen.getByText(/Schätzung aus den bisherigen Pfeilen/)).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledWith(7);
	});

	it('titles the card "Nächster Satz" while the set has not been started', async () => {
		mockGet.mockResolvedValue(
			data({ home: { total: 0, remaining_arrows: 6 }, away: { total: 0, remaining_arrows: 6 } })
		);
		render(MatchSatzchance, props);
		expect(await screen.findByText('Nächster Satz 3')).toBeInTheDocument();
	});

	it('renders nothing when the match is not running', async () => {
		mockGet.mockResolvedValue(data({ running: false, set_number: null, chances: null }));
		const { container } = render(MatchSatzchance, props);
		await waitFor(() => expect(mockGet).toHaveBeenCalled());
		expect(screen.queryByText(/Aktueller Satz/)).not.toBeInTheDocument();
		expect(container.querySelector('.card')).toBeNull();
	});

	it('shows an info alert when there is too little data', async () => {
		mockGet.mockResolvedValue(data({ chances: null }));
		render(MatchSatzchance, props);
		expect(await screen.findByText(/Zu wenig Daten für eine Schätzung/)).toBeInTheDocument();
	});

	it('toasts on the first failed load and shows no card', async () => {
		mockGet.mockRejectedValue(new Error('boom'));
		render(MatchSatzchance, props);
		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		expect(screen.queryByText(/Aktueller Satz/)).not.toBeInTheDocument();
	});

	it('polls every 30 s, pauses in a hidden tab and stops when finished', async () => {
		vi.useFakeTimers();
		render(MatchSatzchance, props);
		await vi.advanceTimersByTimeAsync(0);
		expect(mockGet).toHaveBeenCalledTimes(1);

		await vi.advanceTimersByTimeAsync(30_000);
		expect(mockGet).toHaveBeenCalledTimes(2);

		setVisibility('hidden');
		await vi.advanceTimersByTimeAsync(120_000);
		expect(mockGet).toHaveBeenCalledTimes(2);

		setVisibility('visible'); // sofortige Aktualisierung
		await vi.advanceTimersByTimeAsync(0);
		expect(mockGet).toHaveBeenCalledTimes(3);

		mockGet.mockResolvedValue(data({ running: false, chances: null, set_number: null }));
		await vi.advanceTimersByTimeAsync(30_000);
		expect(mockGet).toHaveBeenCalledTimes(4);
		await vi.advanceTimersByTimeAsync(120_000);
		expect(mockGet).toHaveBeenCalledTimes(4);
	});

	it('never overlaps requests and keeps the last state on a polling error', async () => {
		vi.useFakeTimers();
		render(MatchSatzchance, props);
		await vi.advanceTimersByTimeAsync(0);
		mockGet.mockRejectedValue(new Error('down'));
		await vi.advanceTimersByTimeAsync(30_000);
		expect(toastFromError).not.toHaveBeenCalled();
		expect(screen.getByText('Aktueller Satz 3')).toBeInTheDocument();

		let resolve!: (v: unknown) => void;
		mockGet.mockReturnValue(new Promise((r) => (resolve = r)));
		await vi.advanceTimersByTimeAsync(30_000);
		const calls = mockGet.mock.calls.length;
		setVisibility('hidden');
		setVisibility('visible'); // Request noch offen → kein zweiter
		await vi.advanceTimersByTimeAsync(0);
		expect(mockGet).toHaveBeenCalledTimes(calls);
		resolve(data());
	});

	it('stops polling on destroy', async () => {
		vi.useFakeTimers();
		const { unmount } = render(MatchSatzchance, props);
		await vi.advanceTimersByTimeAsync(0);
		unmount();
		await vi.advanceTimersByTimeAsync(120_000);
		expect(mockGet).toHaveBeenCalledTimes(1);
	});
});
