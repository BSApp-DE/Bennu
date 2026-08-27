export function normalizeUsername(raw: string): string {
	return raw.replace(/ /g, '.').toLowerCase();
}

// Deckt sich mit dem Backend-Validator (accounts/schemas.py, Djangos UnicodeUsernameValidator).
// Original-Schreibweise bleibt hier erhalten (kein Lowercase) — nur für Formulare gedacht, die
// dem Nutzer die eingegebene Groß-/Kleinschreibung bewusst belassen (z.B. Admin-Benutzeranlage).
export function isValidUsername(raw: string): boolean {
	return /^[\w.@+-]+$/.test(raw);
}
