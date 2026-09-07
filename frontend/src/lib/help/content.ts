/**
 * Zentrale Aufbereitung der Doku-Artikel-Metadaten (Frontmatter) für Übersicht (`/hilfe`)
 * und Sidebar (`HilfeSidebar.svelte`) — beide brauchen dieselbe Bereiche-nach-Rolle-
 * Gruppierung und dieselbe Arbeitsabläufe-Liste, daher hier einmal zentral (Issue #47).
 *
 * `eager: true`, da nur die (kleinen) Frontmatter-Metadaten gebraucht werden — der
 * eigentliche Markdown-Inhalt wird erst auf der jeweiligen Detailseite (`DocArticle`,
 * non-eager) nachgeladen.
 */

export interface HelpArticleMeta {
	slug: string;
	title: string;
	rollen: string[];
	teaser?: string;
}

// Reihenfolge spiegelt die bisherigen BookStack-Rollen-Kapitel.
export const ROLLEN_REIHENFOLGE = [
	'besucher',
	'sportleiter',
	'ausrichter',
	'ligaleiter',
	'admin'
] as const;

// Bootstrap-Badge-Farbe je Rolle (Issue #49-Nachbesserung) — rein zur visuellen
// Unterscheidung auf den Arbeitsablauf-Karten, unabhängig von der
// Button-Farb-Semantik aus dem Styleguide (success/danger/... = Aktion, nicht Rolle).
export const ROLLE_BADGE_FARBE: Record<string, string> = {
	besucher: 'secondary',
	sportleiter: 'primary',
	ausrichter: 'info',
	ligaleiter: 'warning',
	admin: 'dark'
};

type ArticleMetaModule = { metadata: { title: string; rollen?: string[]; teaser?: string } };

const bereicheModules = import.meta.glob<ArticleMetaModule>('/content/bereiche/*.md', {
	eager: true
});
const workflowsModules = import.meta.glob<ArticleMetaModule>('/content/workflows/*.md', {
	eager: true
});

function toArticleMeta(
	prefix: string,
	modules: Record<string, ArticleMetaModule>
): HelpArticleMeta[] {
	return Object.entries(modules).map(([path, mod]) => ({
		slug: path.replace(prefix, '').replace(/\.md$/, ''),
		title: mod.metadata.title,
		rollen: mod.metadata.rollen ?? [],
		teaser: mod.metadata.teaser
	}));
}

export const bereiche: HelpArticleMeta[] = toArticleMeta('/content/bereiche/', bereicheModules);
export const arbeitsablaeufe: HelpArticleMeta[] = toArticleMeta(
	'/content/workflows/',
	workflowsModules
);

export function bereicheFuerRolle(rolle: string): HelpArticleMeta[] {
	return bereiche.filter((b) => b.rollen.includes(rolle));
}
