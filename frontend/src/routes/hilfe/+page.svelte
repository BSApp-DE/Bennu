<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Badge, Card, CardBody, CardTitle, CardText, Icon } from '@sveltestrap/sveltestrap';
	import { resolve } from '$app/paths';
	import {
		arbeitsablaeufe,
		bereicheFuerRolle,
		ROLLEN_REIHENFOLGE,
		ROLLE_BADGE_FARBE
	} from '$lib/help/content';
</script>

<h1>{$_('hilfe.titel')}</h1>

{#if arbeitsablaeufe.length > 0}
	<section class="mb-5">
		<h2 class="h4">{$_('hilfe.sidebar.arbeitsablaeufe')}</h2>
		<div class="row g-3">
			{#each arbeitsablaeufe as a (a.slug)}
				<div class="col-md-6 col-lg-4">
					<Card class="h-100">
						<CardBody>
							<CardTitle class="d-flex align-items-center gap-2">
								<Icon name="signpost-split" class="text-primary" />
								<a href={resolve('/hilfe/arbeitsablaeufe/[slug]', { slug: a.slug })}>
									{a.title}
								</a>
							</CardTitle>
							<div class="mb-2 d-flex flex-wrap gap-1">
								{#each a.rollen as rolle (rolle)}
									<Badge color={ROLLE_BADGE_FARBE[rolle] ?? 'secondary'} pill>
										{$_(`hilfe.rollen.${rolle}`)}
									</Badge>
								{/each}
							</div>
							{#if a.teaser}
								<CardText class="text-muted">{a.teaser}</CardText>
							{/if}
						</CardBody>
					</Card>
				</div>
			{/each}
		</div>
	</section>
{/if}

<!-- Eine Card pro Rolle statt einer <ul> (Issue #47-Nachbesserung): eine reine Liste
     ließ die Rollen-Sektionen bei vielen Artikeln wie langer Text mit viel Leerfläche
     neben der Sidebar wirken. Die Artikel-Links selbst laufen mehrspaltig innerhalb der
     Card, damit die Fläche auch bei wenigen Artikeln pro Rolle gefüllt bleibt. -->
<h2 class="h4">{$_('hilfe.rollen_titel')}</h2>
{#each ROLLEN_REIHENFOLGE as rolle (rolle)}
	{@const artikel = bereicheFuerRolle(rolle)}
	{#if artikel.length > 0}
		<section class="mb-4">
			<Card>
				<CardBody>
					<h2 class="card-title h5">{$_(`hilfe.rollen.${rolle}`)}</h2>
					<ul class="list-unstyled row row-cols-1 row-cols-md-2 row-cols-lg-3 g-2 mb-0">
						{#each artikel as a (a.slug)}
							<li class="col">
								<a
									href={resolve('/hilfe/[slug]', { slug: a.slug })}
									class="d-flex align-items-center gap-2"
								>
									<Icon name="file-earmark-text" class="text-primary" />{a.title}
								</a>
							</li>
						{/each}
					</ul>
				</CardBody>
			</Card>
		</section>
	{/if}
{/each}
