<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Icon } from '@sveltestrap/sveltestrap';
	import { page } from '$app/stores';
	import { resolve } from '$app/paths';
	import { arbeitsablaeufe, bereicheFuerRolle, ROLLEN_REIHENFOLGE } from '$lib/help/content';

	// Persistente Sidebar für den /hilfe-Hub (Issue #47): Arbeitsabläufe flach, Bereiche
	// nach Rolle in aufklappbaren Gruppen (native <details>, keine zusätzliche JS-Lib
	// nötig). Aktueller Artikel wird über den Pfad hervorgehoben.
	function isActive(href: string): boolean {
		return $page.url.pathname === href;
	}
</script>

<nav aria-label={$_('hilfe.sidebar.titel')}>
	<h2 class="h6 text-uppercase text-muted d-flex align-items-center gap-2">
		<Icon name="signpost-split" />{$_('hilfe.sidebar.arbeitsablaeufe')}
	</h2>
	<ul class="list-unstyled mb-4">
		{#each arbeitsablaeufe as a (a.slug)}
			{@const href = resolve('/hilfe/arbeitsablaeufe/[slug]', { slug: a.slug })}
			<li>
				<a
					{href}
					class:fw-semibold={isActive(href)}
					aria-current={isActive(href) ? 'page' : undefined}
				>
					{a.title}
				</a>
			</li>
		{/each}
	</ul>

	<h2 class="h6 text-uppercase text-muted">{$_('hilfe.sidebar.bereiche')}</h2>
	{#each ROLLEN_REIHENFOLGE as rolle (rolle)}
		{@const artikel = bereicheFuerRolle(rolle)}
		{#if artikel.length > 0}
			<details open class="mb-2">
				<summary class="fw-semibold">{$_(`hilfe.rollen.${rolle}`)}</summary>
				<ul class="list-unstyled ms-3">
					{#each artikel as a (a.slug)}
						{@const href = resolve('/hilfe/[slug]', { slug: a.slug })}
						<li>
							<a
								{href}
								class:fw-semibold={isActive(href)}
								aria-current={isActive(href) ? 'page' : undefined}
							>
								{a.title}
							</a>
						</li>
					{/each}
				</ul>
			</details>
		{/if}
	{/each}
</nav>
