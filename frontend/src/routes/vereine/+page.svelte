<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { publicApi, type PublicVerein } from '$lib/api/public';
	import { Spinner, Alert } from '@sveltestrap/sveltestrap';

	let vereine = $state<PublicVerein[]>([]);
	let loading = $state(true);
	let error = $state('');
	let selectedRegion = $state('');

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

	const regions = $derived([...new Set(vereine.map((v) => v.region))].sort((a, b) => a.localeCompare(b)));

	const vereineInRegion = $derived(
		selectedRegion
			? vereine
					.filter((v) => v.region === selectedRegion)
					.sort((a, b) => a.name.localeCompare(b.name))
			: []
	);

	function onRegionChange(e: Event) {
		selectedRegion = (e.target as HTMLSelectElement).value;
	}

	function onVereinChange(e: Event) {
		const id = Number((e.target as HTMLSelectElement).value);
		if (id) goto(`/vereine/${id}`);
	}
</script>

<svelte:head>
	<title>{$_('vereine.title')} – BSApp-Liga</title>
</svelte:head>

<div class="container py-5">
	<div class="row justify-content-center">
		<div class="col-12 col-md-8 col-lg-6">
			<div class="text-center mb-5">
				<h1 class="mb-2">{$_('vereine.title')}</h1>
				<p class="text-muted">{$_('vereine.subtitle')}</p>
			</div>

			{#if error}
				<Alert color="danger">{error}</Alert>
			{:else if loading}
				<div class="text-center py-5"><Spinner /></div>
			{:else}
				<div class="card shadow-sm border-0">
					<div class="card-body p-4">
						<div class="mb-3">
							<label class="form-label fw-semibold" for="region-select">
								{$_('vereine.label_region')}
							</label>
							<select
								id="region-select"
								class="form-select form-select-lg"
								value={selectedRegion}
								onchange={onRegionChange}
							>
								<option value="">{$_('vereine.placeholder_region')}</option>
								{#each regions as region (region)}
									<option value={region}>{region}</option>
								{/each}
							</select>
						</div>

						<div>
							<label
								class="form-label fw-semibold"
								class:text-muted={!selectedRegion}
								for="verein-select"
							>
								{$_('vereine.label_verein')}
							</label>
							<select
								id="verein-select"
								class="form-select form-select-lg"
								disabled={!selectedRegion}
								onchange={onVereinChange}
							>
								<option value="">
									{selectedRegion
										? $_('vereine.placeholder_verein_active', {
												values: { n: vereineInRegion.length }
											})
										: $_('vereine.placeholder_verein_disabled')}
								</option>
								{#each vereineInRegion as v (v.id)}
									<option value={v.id}>{v.name}</option>
								{/each}
							</select>
						</div>
					</div>
				</div>

				<p class="text-muted text-center small mt-3">
					{$_('vereine.hint', { values: { total: vereine.length, regions: regions.length } })}
				</p>
			{/if}
		</div>
	</div>
</div>
