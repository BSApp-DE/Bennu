<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { homepageApi, type LigaBerichtListItem } from '$lib/api/homepage';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Spinner, Icon } from '@sveltestrap/sveltestrap';
	import LigaBerichtListItemView from './LigaBerichtListItem.svelte';

	interface Props {
		anzahl?: number;
	}
	let { anzahl = 3 }: Props = $props();

	let berichte = $state<LigaBerichtListItem[]>([]);
	let loading = $state(true);

	onMount(async () => {
		try {
			berichte = await homepageApi.getLigaBerichte(anzahl);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});
</script>

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if berichte.length === 0}
	<p class="text-muted text-center py-3 mb-0">
		<Icon name="journal-text" class="me-1" />{$_('berichte.leer')}
	</p>
{:else}
	<ul class="list-group list-group-flush">
		{#each berichte as bericht (bericht.id)}
			<li class="list-group-item py-3"><LigaBerichtListItemView {bericht} /></li>
		{/each}
	</ul>
	<div class="px-3 py-2 border-top">
		<a href="/berichte" class="text-decoration-none fw-semibold">
			{$_('berichte.alle_lesen')}<Icon name="arrow-right" class="ms-1" />
		</a>
	</div>
{/if}
