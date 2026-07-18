import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi } from 'vitest';
import VorjahrModal from '$lib/components/VorjahrModal.svelte';
import type { VorjahresMannschaftenResponse } from '$lib/api/wettkampf';

// Issue #117: unabhängiger "Schützen mit übernehmen"-Schalter, Vorschlagswert folgt
// "gleiches Sportjahr" beim Umschalten, bleibt danach aber unabhängig manuell änderbar.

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
			mannschaften: [
				{ mannschaft_id: 20, verein_id: 200, verein_name: 'Verein Eigen', position: 1 }
			]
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

function baseProps(gleichesJahr: boolean) {
	return {
		open: true,
		data: makeData(),
		loading: false,
		freePlaces: 4,
		gleichesJahr,
		onConfirm: vi.fn(),
		onCancel: vi.fn(),
		onToggleGleichesJahr: vi.fn()
	};
}

function schuetzenSwitch() {
	return screen.getByRole('checkbox', { name: /Schützen mit übernehmen/i });
}

describe('VorjahrModal – Schützen-Übernahme-Schalter', () => {
	it('is unchecked by default (gleichesJahr=false)', () => {
		render(VorjahrModal, baseProps(false));
		expect(schuetzenSwitch()).not.toBeChecked();
	});

	it('auto-suggests checked when gleichesJahr switches to true', async () => {
		const { rerender } = render(VorjahrModal, baseProps(false));
		expect(schuetzenSwitch()).not.toBeChecked();

		await rerender(baseProps(true));
		expect(schuetzenSwitch()).toBeChecked();
	});

	it('auto-suggests unchecked again when gleichesJahr switches back to false', async () => {
		const { rerender } = render(VorjahrModal, baseProps(true));
		expect(schuetzenSwitch()).toBeChecked();

		await rerender(baseProps(false));
		expect(schuetzenSwitch()).not.toBeChecked();
	});

	it('manual toggle overrides the auto-suggested value independently', async () => {
		const user = userEvent.setup();
		const onConfirm = vi.fn();
		render(VorjahrModal, { ...baseProps(true), onConfirm });
		// Vorschlag durch gleichesJahr=true ist an, Nutzer schaltet manuell ab.
		expect(schuetzenSwitch()).toBeChecked();
		await user.click(schuetzenSwitch());
		expect(schuetzenSwitch()).not.toBeChecked();

		const teamCheckbox = screen.getByText('Verein Unten').closest('label')!.querySelector('input')!;
		await user.click(teamCheckbox);
		await user.click(screen.getByRole('button', { name: /Übernehmen/i }));

		// Manuelle Abwahl gewinnt gegenüber dem Vorschlagswert (gleichesJahr bleibt true).
		expect(onConfirm).toHaveBeenCalledWith([30], false);
	});

	it('passes the current mitSchuetzen value to onConfirm', async () => {
		const user = userEvent.setup();
		const onConfirm = vi.fn();
		render(VorjahrModal, { ...baseProps(true), onConfirm });

		const teamCheckbox = screen.getByText('Verein Unten').closest('label')!.querySelector('input')!;
		await user.click(teamCheckbox);
		await user.click(screen.getByRole('button', { name: /Übernehmen/i }));

		expect(onConfirm).toHaveBeenCalledWith([30], true);
	});
});
