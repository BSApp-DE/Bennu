import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi } from 'vitest';
import VorjahrModal from '$lib/components/VorjahrModal.svelte';
import type { VorjahresMannschaftenResponse } from '$lib/api/wettkampf';

function makeData(): VorjahresMannschaftenResponse {
	return {
		league_above: {
			league_id: 1,
			league_name: 'Oberliga',
			event_exists: true,
			teams: [{ team_id: 10, club_id: 100, club_name: 'Verein Oben', position: 1 }]
		},
		own_league: {
			league_id: 2,
			league_name: 'Gauliga',
			event_exists: true,
			teams: [{ team_id: 20, club_id: 200, club_name: 'Verein Eigen', position: 1 }]
		},
		leagues_below: [
			{
				league_id: 3,
				league_name: 'Kreisliga',
				event_exists: true,
				teams: [{ team_id: 30, club_id: 300, club_name: 'Verein Unten', position: 1 }]
			}
		]
	};
}

describe('VorjahrModal', () => {
	it('renders all three sections when gleichesJahr=false', () => {
		render(VorjahrModal, {
			open: true,
			data: makeData(),
			loading: false,
			freePlaces: 4,
			gleichesJahr: false,
			onConfirm: vi.fn(),
			onCancel: vi.fn(),
			onToggleGleichesJahr: vi.fn()
		});
		expect(screen.getByText('Verein Oben')).toBeInTheDocument();
		expect(screen.getByText('Verein Eigen')).toBeInTheDocument();
		expect(screen.getByText('Verein Unten')).toBeInTheDocument();
	});

	it('shows only "Ligen darunter" when gleichesJahr=true', () => {
		render(VorjahrModal, {
			open: true,
			data: makeData(),
			loading: false,
			freePlaces: 4,
			gleichesJahr: true,
			onConfirm: vi.fn(),
			onCancel: vi.fn(),
			onToggleGleichesJahr: vi.fn()
		});
		expect(screen.queryByText('Verein Oben')).not.toBeInTheDocument();
		expect(screen.queryByText('Verein Eigen')).not.toBeInTheDocument();
		expect(screen.getByText('Verein Unten')).toBeInTheDocument();
	});

	it('switch is unchecked by default (gleichesJahr=false)', () => {
		render(VorjahrModal, {
			open: true,
			data: makeData(),
			loading: false,
			freePlaces: 4,
			gleichesJahr: false,
			onConfirm: vi.fn(),
			onCancel: vi.fn(),
			onToggleGleichesJahr: vi.fn()
		});
		const toggle = screen.getByRole('checkbox', {
			name: /Mannschaften aus gleichem Sportjahr übernehmen/i
		});
		expect(toggle).not.toBeChecked();
	});

	it('calls onToggleGleichesJahr with true when the switch is activated', async () => {
		const user = userEvent.setup();
		const onToggleGleichesJahr = vi.fn();
		render(VorjahrModal, {
			open: true,
			data: makeData(),
			loading: false,
			freePlaces: 4,
			gleichesJahr: false,
			onConfirm: vi.fn(),
			onCancel: vi.fn(),
			onToggleGleichesJahr
		});
		const toggle = screen.getByRole('checkbox', {
			name: /Mannschaften aus gleichem Sportjahr übernehmen/i
		});
		await user.click(toggle);
		expect(onToggleGleichesJahr).toHaveBeenCalledWith(true);
	});
});
