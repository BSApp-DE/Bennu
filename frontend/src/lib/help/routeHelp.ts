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
	'/verwaltung/ligen': 'verwaltungligen',
	'/verwaltung/ligen/[id]': 'ligabearbeiten',
	'/ligen': 'ligauebersicht',
	'/ligen/[liga_id]': 'ligadetailansicht',
	'/ligen/[liga_id]/match/[match_id]': 'matchdetail',
	'/': 'startbildschirm',
	'/news': 'news',
	'/about': 'about',
	'/berichte': 'berichte',
	'/berichte/[id]': 'berichtdetail',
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
	'/verwaltung/druckvorlagen/[id]': 'druckvorlagebearbeiten',
	'/verwaltung/veranstaltungen': 'verwaltungveranstaltungen',
	'/verwaltung/veranstaltungen/[id]': 'veranstaltungbearbeiten',
	'/verwaltung/berichte': 'verwaltungberichte',
	'/verwaltung/berichte/[id]': 'berichtbearbeiten',
	'/durchfuehrung': 'durchfuehrung',
	'/durchfuehrung/[tag_id]': 'durchfuehrungtag',
	'/durchfuehrung/[tag_id]/schusszettel/[match_id]': 'schusszettel',
	'/profile': 'profile',
	// Bewusste Ausnahme von "ein Artikel pro Route" (siehe CLAUDE.md/FACHLICHKEIT.md):
	// Login, Registrierung, Passwort-vergessen und Zugang-anfragen sind ein einziger, trivialer
	// Auth-Flow und teilen sich einen gemeinsamen Artikel.
	'/login': 'anmeldung',
	'/register': 'anmeldung',
	'/passwort-vergessen': 'anmeldung',
	'/zugang-anfragen': 'anmeldung'
};

export function getHelpSlugForRoute(routeId: string | null | undefined): string | null {
	if (!routeId) return null;
	return ROUTE_HELP_SLUGS[routeId] ?? null;
}
