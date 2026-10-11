<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { homepageApi, type NewsBeitragListItem } from '$lib/api/homepage';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Spinner, Icon } from '@sveltestrap/sveltestrap';
	import NewsListItem from './NewsListItem.svelte';

	interface Props {
		anzahl?: number;
	}
	let { anzahl = 3 }: Props = $props();

	let beitraege = $state<NewsBeitragListItem[]>([]);
	let loading = $state(true);

	onMount(async () => {
		try {
			beitraege = await homepageApi.getNews(anzahl);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});
</script>

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if beitraege.length === 0}
	<p class="text-muted text-center py-3 mb-0">
		<Icon name="newspaper" class="me-1" />{$_('news.leer')}
	</p>
{:else}
	<ul class="list-group list-group-flush">
		{#each beitraege as beitrag (beitrag.id)}
			<li class="list-group-item py-3"><NewsListItem {beitrag} /></li>
		{/each}
	</ul>
	<div class="px-3 py-2 border-top">
		<a href="/news" class="text-decoration-none fw-semibold">
			{$_('news.alle_anzeigen')}<Icon name="arrow-right" class="ms-1" />
		</a>
	</div>
{/if}
