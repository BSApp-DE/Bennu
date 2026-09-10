<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Card, CardBody, Icon } from '@sveltestrap/sveltestrap';
	import { page } from '$app/stores';
	import { resolve } from '$app/paths';
	import { arbeitsablaeufe, bereicheFuerRolle, ROLLEN_REIHENFOLGE } from '$lib/help/content';

	// Persistente Sidebar für den /hilfe-Hub (Issue #47): Arbeitsabläufe flach, Bereiche
	// nach Rolle in aufklappbaren Gruppen (native <details>, keine zusätzliche JS-Lib
	// nötig). Je eigene Card, damit sich die Navigation visuell vom Artikel-Inhalt
	// abgrenzt. Bereiche-Gruppen starten zugeklappt (Arbeitsabläufe sind fachlich
	// wichtiger, siehe Issue) — nur die Gruppe der aktuell aktiven Seite öffnet
	// automatisch, damit der Kontext sichtbar bleibt.
	function isActive(href: string): boolean {
		return $page.url.pathname === href;
	}

	function gruppeEnthaeltAktivenLink(rolle: string): boolean {
		return bereicheFuerRolle(rolle).some((a) =>
			isActive(resolve('/hilfe/[slug]', { slug: a.slug }))
		);
	}
</script>

<nav aria-label={$_('hilfe.sidebar.titel')} class="d-flex flex-column gap-3">
	<Card>
		<CardBody>
			<h2 class="h6 text-uppercase text-muted d-flex align-items-center gap-2">
				<Icon name="signpost-split" />{$_('hilfe.sidebar.arbeitsablaeufe')}
			</h2>
			<ul class="list-unstyled mb-0">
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
			{@const changelogHref = resolve('/hilfe/changelog')}
			<a
				href={changelogHref}
				class="d-inline-flex align-items-center gap-1 mt-1"
				class:fw-semibold={isActive(changelogHref)}
				aria-current={isActive(changelogHref) ? 'page' : undefined}
			>
				<Icon name="clock-history" />{$_('hilfe.sidebar.changelog')}
			</a>
		</CardBody>
	</Card>

	<Card>
		<CardBody>
			<h2 class="h6 text-uppercase text-muted">{$_('hilfe.sidebar.bereiche')}</h2>
			{#each ROLLEN_REIHENFOLGE as rolle (rolle)}
				{@const artikel = bereicheFuerRolle(rolle)}
				{#if artikel.length > 0}
					<details open={gruppeEnthaeltAktivenLink(rolle)} class="mb-2">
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
		</CardBody>
	</Card>
</nav>
