import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import PublicFinalBaum from '$lib/components/PublicFinalBaum.svelte';
import { goto } from '$app/navigation';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		getBracket: vi.fn(),
		listVeranstaltungen: vi.fn()
	}
}));

import { publicApi } from '$lib/api/public';

const mockVeranstaltungen = [{ id: 10, sport_year: 2025, phase: 2 }];

const emptyTeam = (placeholder: string) => ({
	team_id: null,
	team_name: null,
	placeholder,
	set_points: null,
	match_points: null,
	is_winner: false
});

const team = (id: number, name: string, satzpunkte: number, ist_sieger: boolean) => ({
	team_id: id,
	team_name: name,
	placeholder: null,
	set_points: satzpunkte,
	match_points: ist_sieger ? 2 : 0,
	is_winner: ist_sieger
});

const mockBracket4 = {
	league_id: 1,
	event_id: 10,
	size: 4,
	rounds: [
		{
			number: 1,
			label: 'Halbfinale',
			is_third_place_round: false,
			matches: [
				{
					match_id: 101,
					round: 1,
					pairing: 1,
					home: team(1, 'Verein A', 6, true),
					away: team(2, 'Verein B', 4, false),
					shoot_off_pending: false,
					bracket_parent_home_id: null,
					bracket_parent_away_id: null
				},
				{
					match_id: 102,
					round: 1,
					pairing: 2,
					home: team(3, 'Verein C', 5, false),
					away: team(4, 'Verein D', 5, false),
					shoot_off_pending: true,
					bracket_parent_home_id: null,
					bracket_parent_away_id: null
				}
			]
		},
		{
			number: 2,
			label: 'Finale',
			is_third_place_round: false,
			matches: [
				{
					match_id: 103,
					round: 2,
					pairing: 1,
					home: emptyTeam('Sieger aus Halbfinale 1'),
					away: emptyTeam('Sieger aus Halbfinale 2'),
					shoot_off_pending: false,
					bracket_parent_home_id: 101,
					bracket_parent_away_id: 102
				}
			]
		}
	]
};

describe('PublicFinalBaum', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(publicApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue(
			mockVeranstaltungen
		);
		localStorage.clear();
	});

	it('shows loading spinner initially', () => {
		(publicApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockReturnValue(
			new Promise(() => {})
		);
		(publicApi.getBracket as ReturnType<typeof vi.fn>).mockReturnValue(new Promise(() => {}));
		render(PublicFinalBaum, { ligaId: 1 });
		expect(screen.getByRole('status')).toBeInTheDocument();
	});

	it('shows empty state when no rounds are returned', async () => {
		(publicApi.getBracket as ReturnType<typeof vi.fn>).mockResolvedValue({
			league_id: 1,
			event_id: 10,
			size: 4,
			rounds: []
		});
		render(PublicFinalBaum, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText(/noch kein Turnierbaum/i)).toBeInTheDocument());
	});

	it('renders round labels and team names', async () => {
		(publicApi.getBracket as ReturnType<typeof vi.fn>).mockResolvedValue(mockBracket4);
		render(PublicFinalBaum, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Halbfinale')).toBeInTheDocument());
		expect(screen.getByText('Finale')).toBeInTheDocument();
		expect(screen.getByText('Verein A')).toBeInTheDocument();
		expect(screen.getByText('Verein B')).toBeInTheDocument();
		expect(publicApi.getBracket).toHaveBeenCalledWith(1, 10);
	});

	it('highlights the winning team', async () => {
		(publicApi.getBracket as ReturnType<typeof vi.fn>).mockResolvedValue(mockBracket4);
		render(PublicFinalBaum, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Verein A')).toBeInTheDocument());
		expect(screen.getByText('Verein A').closest('.bracket-team')).toHaveClass(
			'bracket-team--sieger'
		);
		expect(screen.getByText('Verein B').closest('.bracket-team')).not.toHaveClass(
			'bracket-team--sieger'
		);
	});

	it('shows pending tiebreaker badge', async () => {
		(publicApi.getBracket as ReturnType<typeof vi.fn>).mockResolvedValue(mockBracket4);
		render(PublicFinalBaum, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Verein C')).toBeInTheDocument());
		expect(screen.getByText(/Stechen ausstehend/i)).toBeInTheDocument();
	});

	it('shows placeholder text for open bracket slots', async () => {
		(publicApi.getBracket as ReturnType<typeof vi.fn>).mockResolvedValue(mockBracket4);
		render(PublicFinalBaum, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Sieger aus Halbfinale 1')).toBeInTheDocument());
		expect(screen.getByText('Sieger aus Halbfinale 2')).toBeInTheDocument();
	});

	it('navigates to match detail on click', async () => {
		(publicApi.getBracket as ReturnType<typeof vi.fn>).mockResolvedValue(mockBracket4);
		render(PublicFinalBaum, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Verein A')).toBeInTheDocument());
		const user = userEvent.setup();
		await user.click(screen.getByText('Verein A').closest('button')!);
		expect(goto).toHaveBeenCalledWith('/ligen/1/match/101');
	});

	it('renders connector lines between rounds feeding into the final', async () => {
		(publicApi.getBracket as ReturnType<typeof vi.fn>).mockResolvedValue(mockBracket4);
		const { container } = render(PublicFinalBaum, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Halbfinale')).toBeInTheDocument());
		const connectors = container.querySelectorAll('.bracket-connector-line');
		expect(connectors.length).toBe(1);
	});

	it('shows a Sportjahr filter when multiple seasons are available', async () => {
		(publicApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 10, sport_year: 2025, phase: 2 },
			{ id: 9, sport_year: 2024, phase: 3 }
		]);
		(publicApi.getBracket as ReturnType<typeof vi.fn>).mockResolvedValue(mockBracket4);
		render(PublicFinalBaum, { ligaId: 1 });
		await waitFor(() => expect(screen.getByLabelText(/saison/i)).toBeInTheDocument());
		expect(publicApi.getBracket).toHaveBeenCalledWith(1, 10);

		const user = userEvent.setup();
		await user.selectOptions(screen.getByLabelText(/saison/i), '2024');
		await waitFor(() => expect(publicApi.getBracket).toHaveBeenCalledWith(1, 9));
	});
});
