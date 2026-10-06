/** Geburtsjahr-Regeln (Datensparsamkeit, Issue #91/#93): es wird nur das Jahr gespeichert.
 * Das Backend erzwingt dieselbe Grenze (422); die Prüfung hier spart nur den Roundtrip. */
export const GEBURTSJAHR_MIN = 1900;

export function aktuellesJahr(): number {
	return new Date().getFullYear();
}

export function istGueltigesGeburtsjahr(v: number | string | null | undefined): v is number {
	if (v === null || v === undefined || v === '') return false;
	const n = Number(v);
	return Number.isInteger(n) && n >= GEBURTSJAHR_MIN && n <= aktuellesJahr();
}
