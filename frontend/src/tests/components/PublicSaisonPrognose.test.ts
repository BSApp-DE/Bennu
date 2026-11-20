import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import PublicSaisonPrognose from '$lib/components/PublicSaisonPrognose.svelte';
import type { PublicSeasonSimulation } from '$lib/api/public';

vi.mock('$lib/api/public', () => ({ publicApi: { getSaisonSimulation: vi.fn() } }));

import { publicApi } from '$lib/api/public';

const mockGet = publicApi.getSaisonSimulation as ReturnType<typeof vi.fn>;

const team = (id: number, name: string, probs: number[], over = {}) => ({
	team_id: id,
	name,
	current_place: id,
	place_probabilities: probs,
	champion: probs[0],
	expected_place: 1.8,
	promotion_probability: probs[0],
	relegation_probability: probs[probs.length - 1],
	...over
});

const sim = (over: Partial<PublicSeasonSimulation> = {}): PublicSeasonSimulation => ({
	available: true,
	reason: null,
	calculated_at: '2026-11-20T10:30:00Z',
	data_day: 3,
	runs: 2000,
	promotion_places: 1,
	relegation_places: 1,
	teams: [team(1, 'BSC Alpha', [70.5, 20, 9.5, 0]), team(2, 'SV Beta', [29.5, 50, 20.5, 0])],
	...over
});

async function openSection() {
	const details = document.querySelector('details') as HTMLDetailsElement;
	details.open = true;
	await fireEvent(details, new Event('toggle'));
}

describe('PublicSaisonPrognose', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockGet.mockResolvedValue(sim());
	});

	it('is collapsed and loads nothing until it is opened, then only once', async () => {
		render(PublicSaisonPrognose, { veranstaltungId: 10 });
		expect(screen.getByText('Prognose Saisonende (Schätzung)')).toBeInTheDocument();
		expect(mockGet).not.toHaveBeenCalled();
		await openSection();
		await screen.findByText('BSC Alpha');
		expect(mockGet).toHaveBeenCalledWith(10);
		const details = document.querySelector('details') as HTMLDetailsElement;
		details.open = false;
		await fireEvent(details, new Event('toggle'));
		await openSection();
		expect(mockGet).toHaveBeenCalledTimes(1);
	});

	it('shows the place matrix, champion chance, expected place and the estimate note', async () => {
		render(PublicSaisonPrognose, { veranstaltungId: 10 });
		await openSection();
		expect(await screen.findByText('BSC Alpha')).toBeInTheDocument();
		expect(screen.getAllByText('70,5 %').length).toBeGreaterThan(0);
		expect(screen.getAllByText('1,8').length).toBe(2);
		expect(screen.getByText('Meister')).toBeInTheDocument();
		expect(screen.getByText('Ø Endplatz')).toBeInTheDocument();
		expect(screen.getByText(/Schätzung auf Basis der bisherigen Ergebnisse/)).toBeInTheDocument();
		expect(screen.getByText(/nach Wettkampftag 3/)).toBeInTheDocument();
		expect(screen.getByText(/2000 Simulationsläufe/)).toBeInTheDocument();
		expect(screen.getByText(/Vorteil \(Stern\) ist nicht eingerechnet/)).toBeInTheDocument();
	});

	it('shows promotion/relegation columns from the stored values, without any selector', async () => {
		render(PublicSaisonPrognose, { veranstaltungId: 10 });
		await openSection();
		await screen.findByText('BSC Alpha');
		expect(screen.getByText('Aufstieg')).toBeInTheDocument();
		expect(screen.getByText('Abstieg')).toBeInTheDocument();
		expect(screen.getByText(/die ersten 1 Plätze/)).toBeInTheDocument();
		expect(screen.getByText(/die letzten 1 Plätze/)).toBeInTheDocument();
		expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledTimes(1);
	});

	it('hides the promotion/relegation columns when no places are set', async () => {
		mockGet.mockResolvedValue(sim({ promotion_places: 0, relegation_places: 0 }));
		render(PublicSaisonPrognose, { veranstaltungId: 10 });
		await openSection();
		await screen.findByText('BSC Alpha');
		expect(screen.queryByText('Aufstieg')).not.toBeInTheDocument();
		expect(screen.queryByText('Abstieg')).not.toBeInTheDocument();
	});

	it.each([
		['not_enough_data', /Zu wenig Daten für eine Prognose/],
		['not_running', /nur für laufende Saisons/],
		['not_calculated', /noch nicht berechnet/]
	] as const)('shows an info text for %s', async (reason, text) => {
		mockGet.mockResolvedValue(sim({ available: false, reason, teams: [] }));
		render(PublicSaisonPrognose, { veranstaltungId: 10 });
		await openSection();
		expect(await screen.findByText(text)).toBeInTheDocument();
	});

	it('renders no section for a knockout league', async () => {
		mockGet.mockResolvedValue(sim({ available: false, reason: 'knockout_mode', teams: [] }));
		render(PublicSaisonPrognose, { veranstaltungId: 10 });
		await openSection();
		await waitFor(() => expect(document.querySelector('details')).toBeNull());
	});

	it('shows an error with retry', async () => {
		mockGet.mockRejectedValueOnce(new Error('boom'));
		render(PublicSaisonPrognose, { veranstaltungId: 10 });
		await openSection();
		expect(await screen.findByText(/konnte nicht geladen werden/)).toBeInTheDocument();
		await fireEvent.click(screen.getByRole('button', { name: 'Erneut versuchen' }));
		expect(await screen.findByText('BSC Alpha')).toBeInTheDocument();
		expect(mockGet).toHaveBeenCalledTimes(2);
	});
});
