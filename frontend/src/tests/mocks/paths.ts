// Minimal-Mock für `$app/paths`, das `vitest.config.ts` nicht über `sveltekit()`
// (SSR-Kompilierung, siehe CLAUDE.md) sondern direkt über `svelte()` lädt — SvelteKits
// echtes `resolve()` braucht Routing-Infrastruktur, die außerhalb der echten App nicht
// existiert. Für Komponenten-Tests reicht die Identität: unsere Aufrufe übergeben nie
// Routen mit Parametern, die eine echte Auflösung bräuchten (z.B. `resolve('/hilfe')`).
export const base = '';
export const assets = '';
export function resolve(id: string): string {
	return id;
}
