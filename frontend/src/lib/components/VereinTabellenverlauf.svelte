<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { publicApi, type VereinTabellenverlaufLiga } from '$lib/api/public';
	import { Spinner, Alert } from '@sveltestrap/sveltestrap';
	import VereinTabellenverlaufChart from './VereinTabellenverlaufChart.svelte';

	interface Props {
		vereinId: number;
	}
	let { vereinId }: Props = $props();

	let data = $state<VereinTabellenverlaufLiga[]>([]);
	let loading = $state(true);
	let error = $state('');

	onMount(async () => {
		loading = true;
		error = '';
		try {
			data = await publicApi.getVereinTabellenverlauf(vereinId);
		} catch {
			error = $_('verein.error_load');
		} finally {
			loading = false;
		}
	});
</script>

{#if error}
	<Alert color="danger">{error}</Alert>
{:else if loading}
	<div class="text-center py-5"><Spinner /></div>
{:else if data.length === 0}
	<p class="text-muted text-center py-4">{$_('verein.keine_verlauf')}</p>
{:else}
	{#each data as liga (liga.liga_id)}
		<div class="mb-5">
			<h5 class="fw-semibold mb-3">{liga.liga_name}</h5>
			<div class="card shadow-sm border-0">
				<div class="card-body">
					<VereinTabellenverlaufChart {liga} />
				</div>
			</div>
			{#if liga.serien.length > 0}
				<p class="text-muted small mt-2 mb-0">
					{$_('verein.verlauf_hinweis')}
				</p>
			{/if}
		</div>
	{/each}
{/if}
