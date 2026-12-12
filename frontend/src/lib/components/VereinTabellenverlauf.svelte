<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { publicApi, type VereinTabellenverlaufLiga } from '$lib/api/public';
	import { Spinner, Icon } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import VereinTabellenverlaufChart from './VereinTabellenverlaufChart.svelte';

	interface Props {
		vereinId: number;
	}
	let { vereinId }: Props = $props();

	let data = $state<VereinTabellenverlaufLiga[]>([]);
	let loading = $state(true);

	onMount(async () => {
		loading = true;
		try {
			data = await publicApi.getVereinTabellenverlauf(vereinId);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});
</script>

{#if loading}
	<div class="text-center py-5"><Spinner /></div>
{:else if data.length === 0}
	<p class="text-muted text-center py-4">{$_('verein.keine_verlauf')}</p>
{:else}
	{#each data as liga (liga.league_id)}
		<div class="card mb-2">
			<div class="card-header fw-semibold">
				<Icon name="graph-up" class="me-1" />{liga.league_name}
			</div>
			<div class="card-body">
				<VereinTabellenverlaufChart {liga} />
			</div>
		</div>
		{#if liga.series.length > 0}
			<p class="text-muted small mb-4">{$_('verein.verlauf_hinweis')}</p>
		{/if}
	{/each}
{/if}
