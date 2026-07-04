import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi } from 'vitest';
import VorjahrModal from '$lib/components/VorjahrModal.svelte';
import type { VorjahresMannschaftenResponse } from '$lib/api/wettkampf';

function makeData(): VorjahresMannschaftenResponse {
	return {
		liga_darueber: {
			liga_id: 1,
			liga_name: 'Oberliga',
			veranstaltung_exists: true,
			mannschaften: [{ mannschaft_id: 10, verein_id: 100, verein_name: 'Verein Oben', position: 1 }]
		},
		eigene_liga: {
			liga_id: 2,
			liga_name: 'Gauliga',
			veranstaltung_exists: true,
			mannschaften: [{ mannschaft_id: 20, verein_id: 200, verein_name: 'Verein Eigen', position: 1 }]
		},
		ligen_darunter: [
			{
				liga_id: 3,
				liga_name: 'Kreisliga',
				veranstaltung_exists: true,
				mannschaften: [
					{ mannschaft_id: 30, verein_id: 300, verein_name: 'Verein Unten', position: 1 }
				]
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
