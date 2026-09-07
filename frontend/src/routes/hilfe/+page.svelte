<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Card, CardBody, CardTitle, CardText, Icon } from '@sveltestrap/sveltestrap';
	import { resolve } from '$app/paths';
	import { arbeitsablaeufe, bereicheFuerRolle, ROLLEN_REIHENFOLGE } from '$lib/help/content';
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
