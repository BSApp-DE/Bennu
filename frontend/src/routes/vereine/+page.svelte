<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { publicApi, type PublicVerein } from '$lib/api/public';
	import { Spinner, Alert } from '@sveltestrap/sveltestrap';

	let vereine = $state<PublicVerein[]>([]);
	let loading = $state(true);
	let error = $state('');
	let search = $state('');

	onMount(async () => {
		loading = true;
		error = '';
		try {
			vereine = await publicApi.listVereine();
		} catch {
			error = $_('vereine.error_load');
		} finally {
			loading = false;
		}
	});

	const filtered = $derived(
		search.trim()
			? vereine.filter(
					(v) =>
						v.name.toLowerCase().includes(search.toLowerCase()) ||
						v.region.toLowerCase().includes(search.toLowerCase())
				)
			: vereine
	);

	const byRegion = $derived(() => {
		const map = new Map<string, PublicVerein[]>();
		for (const v of filtered) {
			if (!map.has(v.region)) map.set(v.region, []);
			map.get(v.region)!.push(v);
		}
		return [...map.entries()].sort(([a], [b]) => a.localeCompare(b));
	});
</script>

<svelte:head>
	<title>{$_('vereine.title')} – BSApp-Liga</title>
</svelte:head>

<div class="container py-4">
	<h1 class="mb-4">{$_('vereine.title')}</h1>

	{#if error}
		<Alert color="danger">{error}</Alert>
	{:else if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<div class="mb-4" style="max-width: 340px;">
			<input
				type="search"
				class="form-control"
				placeholder={$_('vereine.search_placeholder')}
				bind:value={search}
			/>
		</div>

		{#if filtered.length === 0}
			<p class="text-muted text-center py-4">{$_('vereine.no_results')}</p>
		{:else}
			{#each byRegion() as [region, vereineInRegion] (region)}
				<h5 class="fw-semibold text-muted mb-2 mt-4">{region}</h5>
				<div class="row g-3 mb-2">
					{#each vereineInRegion as v (v.id)}
						<div class="col-12 col-sm-6 col-md-4 col-lg-3">
							<button
								type="button"
								class="card border-0 shadow-sm h-100 w-100 text-start verein-card"
								onclick={() => goto(`/vereine/${v.id}`)}
							>
								<div class="card-body d-flex align-items-center gap-2 py-3">
									<div>
										<div class="fw-semibold">{v.name}</div>
									</div>
								</div>
							</button>
						</div>
					{/each}
				</div>
			{/each}
		{/if}
	{/if}
</div>

<style>
	.verein-card {
		cursor: pointer;
		transition: box-shadow 0.15s, transform 0.1s;
		background: white;
	}
	.verein-card:hover {
		box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12) !important;
		transform: translateY(-1px);
	}
</style>
