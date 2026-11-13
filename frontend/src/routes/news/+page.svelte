<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { homepageApi, type NewsBeitragListItem } from '$lib/api/homepage';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Container, Spinner, Icon, Card, CardBody } from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import NewsListItem from '$lib/components/homepage/NewsListItem.svelte';

	let beitraege = $state<NewsBeitragListItem[]>([]);
	let loading = $state(true);

	onMount(async () => {
		try {
			beitraege = await homepageApi.getAlleNews();
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});
</script>

<svelte:head>
	<title>{$_('news.title')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<Breadcrumb items={[{ label: $_('news.startseite'), href: '/' }, { label: $_('news.title') }]} />
	<h1 class="h3 mb-4"><Icon name="newspaper" class="me-2 text-primary" />{$_('news.title')}</h1>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if beitraege.length === 0}
		<p class="text-muted text-center py-4">{$_('news.leer')}</p>
	{:else}
		<Card class="border-0 shadow-sm">
			<CardBody class="p-0">
				<ul class="list-group list-group-flush">
					{#each beitraege as beitrag (beitrag.id)}
						<li class="list-group-item py-3"><NewsListItem {beitrag} /></li>
					{/each}
				</ul>
			</CardBody>
		</Card>
	{/if}
</Container>
