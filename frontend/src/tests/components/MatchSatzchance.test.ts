import { render, screen } from '@testing-library/svelte';
import { describe, it, expect } from 'vitest';
import MatchSatzchance from '$lib/components/MatchSatzchance.svelte';
import type { PublicMatchSatzchance } from '$lib/api/public';

const data = (over: Partial<PublicMatchSatzchance> = {}): PublicMatchSatzchance => ({
	match_id: 7,
	running: true,
	set_number: 3,
	home: { total: 38, remaining_arrows: 2 },
	away: { total: 35, remaining_arrows: 3 },
	chances: { home_win: 55.5, draw: 14.5, away_win: 30.0 },
	data_basis: 'shooters',
	...over
});

const names = { homeName: 'BSC', awayName: 'SV Gast' };

describe('MatchSatzchance', () => {
	it('shows score, chances as text and the estimate note', () => {
		render(MatchSatzchance, { data: data(), ...names });
		expect(screen.getByText('Aktueller Satz 3')).toBeInTheDocument();
		expect(screen.getByText(/BSC: 38 Ringe, noch 2 Pfeile/)).toBeInTheDocument();
		expect(screen.getByText(/SV Gast: 35 Ringe, noch 3 Pfeile/)).toBeInTheDocument();
		expect(screen.getByText(/Satzgewinn BSC 55,5 %/)).toBeInTheDocument();
		expect(screen.getByText(/Unentschieden \(1:1\) 14,5 %/)).toBeInTheDocument();
		expect(screen.getByText(/Satzgewinn SV Gast 30,0 %/)).toBeInTheDocument();
		expect(screen.getByText(/Schätzung aus den bisherigen Pfeilen/)).toBeInTheDocument();
	});

	it('titles the card "Nächster Satz" while the set has not been started', () => {
		render(MatchSatzchance, {
			data: data({
				home: { total: 0, remaining_arrows: 6 },
				away: { total: 0, remaining_arrows: 6 }
			}),
			...names
		});
		expect(screen.getByText('Nächster Satz 3')).toBeInTheDocument();
	});

	it('renders nothing when the match is not running or there is no data', () => {
		const { container, rerender } = render(MatchSatzchance, {
			data: data({ running: false, set_number: null, chances: null }),
			...names
		});
		expect(container.querySelector('.card')).toBeNull();
		rerender({ data: null, ...names });
		expect(container.querySelector('.card')).toBeNull();
	});

	it('shows an info alert when there is too little data', () => {
		render(MatchSatzchance, { data: data({ chances: null }), ...names });
		expect(screen.getByText(/Zu wenig Daten für eine Schätzung/)).toBeInTheDocument();
	});
});
