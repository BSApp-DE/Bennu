/**
 * Zentrale Route→Hilfe-Slug-Zuordnung für das kontextsensitive Navbar-Hilfe-Icon
 * (Issue #43). Fehlt ein Eintrag für die aktuelle Route, fällt das Icon auf die
 * `/hilfe`-Übersicht zurück (siehe `+layout.svelte`) — Seiten bekommen ihren
 * Eintrag hier, sobald ein passender `content/bereiche/*.md`-Artikel existiert
 * (Migration siehe Issue #46).
 *
 * Key = SvelteKit-Route-ID (`$page.route.id`, z.B. `/verwaltung/ligen`), nicht
 * die URL — bei dynamischen Routen also `[id]` literal, nicht der tatsächliche
 * Wert.
 */
export const ROUTE_HELP_SLUGS: Record<string, string> = {
	// Referenz-Platzierung aus Issue #43 — Platzhalter-Artikel aus #42, wird mit der
	// Migration der Verwaltungs-Ligen-Seite (Issue #46, eigene BookStack-Seite "Ligen")
	// auf einen echten Artikel umgehängt. Nicht zu verwechseln mit den beiden
	// Ligen-Artikeln unten — /verwaltung/ligen ist die Admin-CRUD-Seite, /ligen die
	// öffentliche Ligaübersicht.
	'/verwaltung/ligen': 'beispiel',
	'/ligen': 'ligauebersicht',
	'/ligen/[liga_id]': 'ligadetailansicht',
	'/': 'startbildschirm',
	'/vereine': 'vereine',
	'/vereine/[id]': 'vereinsdetails',
	'/mannschaften/[id]': 'mannschaft',
	'/schuetzen/[id]': 'schuetze',
	'/verwaltung': 'verwaltung',
	'/verwaltung/vereine': 'verwaltungvereine',
	'/verwaltung/vereine/[id]': 'vereinbearbeiten',
	'/verwaltung/mannschaften/[id]': 'mannschaftverwalten',
	'/verwaltung/mitglieder': 'verwaltungmitglieder',
	'/verwaltung/mitglieder/[id]': 'mitgliedbearbeiten',
	'/verwaltung/regionen': 'regionen',
	'/verwaltung/mannschaften': 'mannschaftenuebersicht',
	'/verwaltung/druckvorlagen': 'verwaltungdruckvorlagen',
	'/verwaltung/druckvorlagen/[id]': 'druckvorlagebearbeiten'
};

export function getHelpSlugForRoute(routeId: string | null | undefined): string | null {
	if (!routeId) return null;
	return ROUTE_HELP_SLUGS[routeId] ?? null;
}
