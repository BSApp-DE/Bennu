<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { homepageApi, type LigaBerichtListItem } from '$lib/api/homepage';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Container, Spinner, Icon, Card, CardBody } from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import LigaBerichtListItemView from '$lib/components/homepage/LigaBerichtListItem.svelte';

	let berichte = $state<LigaBerichtListItem[]>([]);
	let loading = $state(true);

	onMount(async () => {
		try {
			berichte = await homepageApi.getAlleLigaBerichte();
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});
</script>

<svelte:head>
	<title>{$_('berichte.title')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<Breadcrumb
		items={[{ label: $_('berichte.startseite'), href: '/' }, { label: $_('berichte.title') }]}
	/>
	<h1 class="h3 mb-4">
		<Icon name="journal-text" class="me-2 text-primary" />{$_('berichte.title')}
	</h1>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if berichte.length === 0}
		<p class="text-muted text-center py-4">{$_('berichte.leer')}</p>
	{:else}
		<Card class="border-0 shadow-sm">
			<CardBody class="p-0">
				<ul class="list-group list-group-flush">
					{#each berichte as bericht (bericht.id)}
						<li class="list-group-item py-3"><LigaBerichtListItemView {bericht} /></li>
					{/each}
				</ul>
			</CardBody>
		</Card>
	{/if}
</Container>
