<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Container } from '@sveltestrap/sveltestrap';
	import { resolve } from '$app/paths';

	interface Bereich {
		slug: string;
		title: string;
		rollen: string[];
	}

	// Reihenfolge spiegelt die bisherigen BookStack-Rollen-Kapitel.
	const ROLLEN_REIHENFOLGE = [
		'besucher',
		'sportleiter',
		'ausrichter',
		'ligaleiter',
		'admin'
	] as const;

	// `eager: true`, da hier nur die (kleinen) Frontmatter-Metadaten aller Artikel
	// gebraucht werden, um die Liste zu bauen — der eigentliche Markdown-Inhalt wird
	// erst auf der Detailseite (`DocArticle`, non-eager) nachgeladen.
	const modules = import.meta.glob<{ metadata: { title: string; rollen: string[] } }>(
		'/content/bereiche/*.md',
		{ eager: true }
	);

	const bereiche: Bereich[] = Object.entries(modules).map(([path, mod]) => ({
		slug: path.replace('/content/bereiche/', '').replace(/\.md$/, ''),
		title: mod.metadata.title,
		rollen: mod.metadata.rollen ?? []
	}));

	function bereicheFuerRolle(rolle: string): Bereich[] {
		return bereiche.filter((b) => b.rollen.includes(rolle));
	}
</script>

<Container class="py-4">
	<h1>{$_('hilfe.titel')}</h1>

	{#each ROLLEN_REIHENFOLGE as rolle (rolle)}
		{@const artikel = bereicheFuerRolle(rolle)}
		{#if artikel.length > 0}
			<section class="mb-4">
				<h2 class="h4">{$_(`hilfe.rollen.${rolle}`)}</h2>
				<ul class="list-unstyled">
					{#each artikel as a (a.slug)}
						<li><a href={resolve('/hilfe/[slug]', { slug: a.slug })}>{a.title}</a></li>
					{/each}
				</ul>
			</section>
		{/if}
	{/each}
</Container>
