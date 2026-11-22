<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { publicApi, type VereinTabellenverlaufLiga } from '$lib/api/public';
	import { Spinner } from '@sveltestrap/sveltestrap';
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
		<div class="mb-5">
			<h5 class="fw-semibold mb-3">{liga.league_name}</h5>
			<div class="card shadow-sm border-0">
				<div class="card-body">
					<VereinTabellenverlaufChart {liga} />
				</div>
			</div>
			{#if liga.series.length > 0}
				<p class="text-muted small mt-2 mb-0">
					{$_('verein.verlauf_hinweis')}
				</p>
			{/if}
		</div>
	{/each}
{/if}
