import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect } from 'vitest';
import Wrapper from './MitgliedFormFieldsWrapper.svelte';
import { aktuellesJahr, istGueltigesGeburtsjahr } from '$lib/utils/geburtsjahr';

describe('MitgliedFormFields – Geburtsjahr (Issue #93)', () => {
	it('zeigt ein Pflichtfeld "Geburtsjahr" und kein Geburtsdatum', () => {
		render(Wrapper);
		const feld = screen.getByLabelText(/Geburtsjahr/);
		expect(feld).toBeRequired();
		expect(screen.queryByLabelText(/Geburtsdatum/)).not.toBeInTheDocument();
	});

	it('ist eine Zahleneingabe mit Wertebereich 1900 bis aktuelles Jahr', () => {
		render(Wrapper);
		const feld = screen.getByLabelText(/Geburtsjahr/);
		expect(feld).toHaveAttribute('type', 'number');
		expect(feld).toHaveAttribute('id', 'geburtsjahr');
		expect(feld).toHaveAttribute('min', '1900');
		expect(feld).toHaveAttribute('max', String(aktuellesJahr()));
	});

	it('zeigt den Hinweis zur Datensparsamkeit mit dem aktuellen Jahr', () => {
		render(Wrapper);
		expect(screen.getByText(new RegExp(`1900 bis ${aktuellesJahr()}`))).toBeInTheDocument();
		expect(screen.getByText(/nur das Jahr gespeichert/)).toBeInTheDocument();
	});

	it('übernimmt die Eingabe als Zahl', async () => {
		render(Wrapper);
		await userEvent.type(screen.getByLabelText(/Geburtsjahr/), '1987');
		expect(screen.getByTestId('wert')).toHaveTextContent('1987');
	});

	it('zeigt einen vorhandenen Wert an', () => {
		render(Wrapper, { startJahr: 1975 });
		expect(screen.getByLabelText(/Geburtsjahr/)).toHaveValue(1975);
	});
});

describe('istGueltigesGeburtsjahr', () => {
	it('akzeptiert die Grenzen 1900 und das aktuelle Jahr', () => {
		expect(istGueltigesGeburtsjahr(1900)).toBe(true);
		expect(istGueltigesGeburtsjahr(aktuellesJahr())).toBe(true);
	});

	it('lehnt Werte außerhalb des Bereichs, Kommazahlen und leere Werte ab', () => {
		expect(istGueltigesGeburtsjahr(1899)).toBe(false);
		expect(istGueltigesGeburtsjahr(aktuellesJahr() + 1)).toBe(false);
		expect(istGueltigesGeburtsjahr(1990.5)).toBe(false);
		expect(istGueltigesGeburtsjahr(null)).toBe(false);
		expect(istGueltigesGeburtsjahr(undefined)).toBe(false);
		expect(istGueltigesGeburtsjahr('')).toBe(false);
		expect(istGueltigesGeburtsjahr('abc')).toBe(false);
	});

	it('akzeptiert numerische Strings im gültigen Bereich', () => {
		expect(istGueltigesGeburtsjahr('1990')).toBe(true);
	});
});
