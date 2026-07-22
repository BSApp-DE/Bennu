export function normalizeUsername(raw: string): string {
	return raw.replace(/ /g, '.').toLowerCase();
}
