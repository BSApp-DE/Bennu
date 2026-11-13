<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { publicApi, type PublicRegion, type PublicVerein } from '$lib/api/public';
	import { Container, Spinner, Icon, Button } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';

	// ── State ────────────────────────────────────────────────────────────────
	let allRegionen = $state<PublicRegion[]>([]);
	let allVereine = $state<PublicVerein[]>([]);
	let loading = $state(true);

	// Wizard-Schritt: 'region' | 'clubs'
	let step = $state<'region' | 'clubs'>('region');

	// Navigationspfad durch die Regions-Hierarchie
	let regionPath = $state<PublicRegion[]>([]);

	// Aktuell angezeigte Eltern-ID (null = Top-Level)
	const currentParentId = $derived(regionPath.length > 0 ? regionPath[regionPath.length - 1].id : null);

	// Ausgewählte Blatt-Region für Schritt 2
	let selectedRegion = $state<PublicRegion | null>(null);

	// Suchbegriff
	let regionSearch = $state('');
	let clubSearch = $state('');

	// ── Laden ────────────────────────────────────────────────────────────────
	onMount(async () => {
		loading = true;
		try {
			[allRegionen, allVereine] = await Promise.all([
				publicApi.listRegionen(),
				publicApi.listVereine()
			]);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});

	// ── Hilfsfunktionen ──────────────────────────────────────────────────────

	// Alle Nachfahren-IDs einer Region (inkl. sich selbst)
	function descendantIds(regionId: number): Set<number> {
		const ids = new Set<number>([regionId]);
		const stack = [regionId];
		while (stack.length) {
			const cur = stack.pop()!;
			allRegionen.filter((r) => r.parent_id === cur).forEach((r) => {
				ids.add(r.id);
				stack.push(r.id);
			});
		}
		return ids;
	}

	// Anzahl Vereine in einer Region (inkl. Sub-Regionen)
	function clubCount(regionId: number): number {
		const ids = descendantIds(regionId);
		return allVereine.filter((v) => ids.has(v.region_id)).length;
	}

	// Hat eine Region Sub-Regionen?
	function hasChildren(regionId: number): boolean {
		return allRegionen.some((r) => r.parent_id === regionId);
	}

	// ── Wizard-Navigation ────────────────────────────────────────────────────

	function selectRegion(region: PublicRegion) {
		regionSearch = '';
		if (hasChildren(region.id)) {
			regionPath = [...regionPath, region];
		} else {
			selectedRegion = region;
			step = 'clubs';
			clubSearch = '';
		}
	}

	function goBack() {
		if (step === 'clubs') {
			step = 'region';
			selectedRegion = null;
		} else if (regionPath.length > 0) {
			regionPath = regionPath.slice(0, -1);
			regionSearch = '';
		}
	}

	function goToBreadcrumb(index: number) {
		regionPath = regionPath.slice(0, index + 1);
		regionSearch = '';
	}

	// ── Gefilterte Listen ────────────────────────────────────────────────────

	const visibleRegionen = $derived(() => {
		const q = regionSearch.trim().toLowerCase();
		if (q) return [];
		return allRegionen.filter((r) => r.parent_id === currentParentId);
	});

	// Suchtrefferliste für Suche ohne Regionsauswahl (zwei Abschnitte)
	const searchResultRegionen = $derived(() => {
		const q = regionSearch.trim().toLowerCase();
		if (!q) return [];
		return allRegionen.filter((r) => r.name.toLowerCase().includes(q));
	});

	const searchResultVereine = $derived(() => {
		const q = regionSearch.trim().toLowerCase();
		if (!q) return [];
		return allVereine
			.filter((v) => v.name.toLowerCase().includes(q))
			.sort((a, b) => a.name.localeCompare(b.name));
	});

	const isSearching = $derived(() => regionSearch.trim().length > 0);

	const visibleVereine = $derived(() => {
		if (!selectedRegion) return [];
		const ids = descendantIds(selectedRegion.id);
		const q = clubSearch.trim().toLowerCase();
		return allVereine
			.filter((v) => ids.has(v.region_id) && (!q || v.name.toLowerCase().includes(q)))
			.sort((a, b) => a.name.localeCompare(b.name));
	});
</script>

<svelte:head>
	<title>{$_('vereine_hub.title')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<h1 class="mb-1">{$_('vereine_hub.title')}</h1>
	<p class="text-muted mb-4">{$_('vereine_hub.subtitle')}</p>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}

		<!-- ── Schritt 1: Regionen ──────────────────────────────────────────── -->
		{#if step === 'region'}

			<!-- Breadcrumb + Zurück -->
			{#if regionPath.length > 0}
				<div class="d-flex align-items-center gap-2 mb-3">
					<Button color="outline-secondary" size="sm" onclick={goBack}>
						<Icon name="arrow-left" class="me-1" />{$_('vereine_hub.zurueck')}
					</Button>
					<nav aria-label="breadcrumb" class="mb-0">
						<ol class="breadcrumb mb-0 small">
							<li class="breadcrumb-item">
								<button
									type="button"
									class="btn btn-link btn-sm p-0 text-decoration-none"
									onclick={() => { regionPath = []; regionSearch = ''; }}
								>
									{$_('vereine_hub.alle_regionen')}
								</button>
							</li>
							{#each regionPath as crumb, i (crumb.id)}
								{#if i < regionPath.length - 1}
									<li class="breadcrumb-item">
										<button
											type="button"
											class="btn btn-link btn-sm p-0 text-decoration-none"
											onclick={() => goToBreadcrumb(i)}
										>
											{crumb.name}
										</button>
									</li>
								{:else}
									<li class="breadcrumb-item active">{crumb.name}</li>
								{/if}
							{/each}
						</ol>
					</nav>
				</div>
			{/if}

			<!-- Suche -->
			<div class="mb-4" style="max-width: 360px;">
				<div class="input-group">
					<span class="input-group-text"><Icon name="search" /></span>
					<input
						type="search"
						class="form-control"
						placeholder={$_('vereine_hub.search_region')}
						bind:value={regionSearch}
					/>
				</div>
			</div>

			<!-- Karten / Suchergebnisse -->
			{#if isSearching()}
				<!-- Suchergebnis: zwei Abschnitte -->
				{#if searchResultRegionen().length === 0 && searchResultVereine().length === 0}
					<p class="text-muted text-center py-4">{$_('vereine_hub.no_results')}</p>
				{/if}
				{#if searchResultRegionen().length > 0}
					<h6 class="text-muted text-uppercase small mb-2">{$_('vereine_hub.section_regionen')}</h6>
					<div class="row g-3 mb-4">
						{#each searchResultRegionen() as region (region.id)}
							{@const count = clubCount(region.id)}
							{@const sub = hasChildren(region.id)}
							<div class="col-6 col-sm-4 col-md-3 col-xl-2">
								<button
									type="button"
									class="wizard-card card border-0 shadow-sm h-100 w-100 p-0"
									onclick={() => selectRegion(region)}
									disabled={count === 0}
								>
									<div class="card-body d-flex flex-column align-items-center justify-content-center gap-2 py-3 px-2">
										{#if region.logo_url}
											<img src={region.logo_url} alt={region.name} class="entity-logo logo-surface" />
										{:else}
											<div class="entity-logo-placeholder text-secondary">
												<Icon name="geo-alt" style="font-size: 2.2rem;" />
											</div>
										{/if}
										<span class="fw-semibold small text-center lh-sm">{region.name}</span>
										<div class="d-flex align-items-center gap-1 mt-auto">
											{#if sub}
												<span class="badge bg-secondary-subtle text-secondary-emphasis small">
													<Icon name="diagram-3" />
												</span>
											{/if}
											<span class="badge bg-primary-subtle text-primary-emphasis small">
												{count} {$_('vereine_hub.count_label')}
											</span>
										</div>
									</div>
								</button>
							</div>
						{/each}
					</div>
				{/if}
				{#if searchResultVereine().length > 0}
					<h6 class="text-muted text-uppercase small mb-2">{$_('vereine_hub.section_vereine')}</h6>
					<div class="row g-3">
						{#each searchResultVereine() as v (v.id)}
							<div class="col-6 col-sm-4 col-md-3 col-xl-2">
								<button
									type="button"
									class="wizard-card card border-0 shadow-sm h-100 w-100 p-0"
									onclick={() => goto(`/vereine/${v.id}`)}
								>
									<div class="card-body d-flex flex-column align-items-center justify-content-center gap-2 py-3 px-2">
										{#if v.logo_url}
											<img src={v.logo_url} alt={v.name} class="entity-logo logo-surface" />
										{:else}
											<div class="entity-logo-placeholder text-secondary">
												<Icon name="shield" style="font-size: 2.2rem;" />
											</div>
										{/if}
										<span class="fw-semibold small text-center lh-sm">{v.name}</span>
										<span class="badge bg-secondary-subtle text-secondary-emphasis small">{v.region}</span>
									</div>
								</button>
							</div>
						{/each}
					</div>
				{/if}
			{:else if visibleRegionen().length === 0}
				<p class="text-muted text-center py-4">{$_('vereine_hub.no_results')}</p>
			{:else}
				<div class="row g-3">
					{#each visibleRegionen() as region (region.id)}
						{@const count = clubCount(region.id)}
						{@const sub = hasChildren(region.id)}
						<div class="col-6 col-sm-4 col-md-3 col-xl-2">
							<button
								type="button"
								class="wizard-card card border-0 shadow-sm h-100 w-100 p-0"
								onclick={() => selectRegion(region)}
								disabled={count === 0}
							>
								<div class="card-body d-flex flex-column align-items-center justify-content-center gap-2 py-3 px-2">
									{#if region.logo_url}
										<img src={region.logo_url} alt={region.name} class="entity-logo logo-surface" />
									{:else}
										<div class="entity-logo-placeholder text-secondary">
											<Icon name="geo-alt" style="font-size: 2.2rem;" />
										</div>
									{/if}
									<span class="fw-semibold small text-center lh-sm">{region.name}</span>
									<div class="d-flex align-items-center gap-1 mt-auto">
										{#if sub}
											<span class="badge bg-secondary-subtle text-secondary-emphasis small">
												<Icon name="diagram-3" />
											</span>
										{/if}
										<span class="badge bg-primary-subtle text-primary-emphasis small">
											{count} {$_('vereine_hub.count_label')}
										</span>
									</div>
								</div>
							</button>
						</div>
					{/each}
				</div>
			{/if}

		<!-- ── Schritt 2: Vereine ───────────────────────────────────────────── -->
		{:else if step === 'clubs'}

			<!-- Zurück + Header -->
			<div class="d-flex align-items-center gap-3 mb-4 flex-wrap">
				<Button color="outline-secondary" size="sm" onclick={goBack}>
					<Icon name="arrow-left" class="me-1" />{$_('vereine_hub.zurueck')}
				</Button>
				<div>
					<h4 class="mb-0 fw-semibold">{selectedRegion?.name}</h4>
					<span class="text-muted small">{visibleVereine().length} {$_('vereine_hub.count_label')}</span>
				</div>
			</div>

			<!-- Suche -->
			<div class="mb-4" style="max-width: 360px;">
				<div class="input-group">
					<span class="input-group-text"><Icon name="search" /></span>
					<input
						type="search"
						class="form-control"
						placeholder={$_('vereine_hub.search_club')}
						bind:value={clubSearch}
					/>
				</div>
			</div>

			{#if visibleVereine().length === 0}
				<p class="text-muted text-center py-4">{$_('vereine_hub.no_results')}</p>
			{:else}
				<div class="row g-3">
					{#each visibleVereine() as v (v.id)}
						<div class="col-6 col-sm-4 col-md-3 col-xl-2">
							<button
								type="button"
								class="wizard-card card border-0 shadow-sm h-100 w-100 p-0"
								onclick={() => goto(`/vereine/${v.id}`)}
							>
								<div class="card-body d-flex flex-column align-items-center justify-content-center gap-2 py-3 px-2">
									{#if v.logo_url}
										<img src={v.logo_url} alt={v.name} class="entity-logo logo-surface" />
									{:else}
										<div class="entity-logo-placeholder text-secondary">
											<Icon name="shield" style="font-size: 2.2rem;" />
										</div>
									{/if}
									<span class="fw-semibold small text-center lh-sm">{v.name}</span>
								</div>
							</button>
						</div>
					{/each}
				</div>
			{/if}

		{/if}
	{/if}
</Container>

<style>
	.wizard-card {
		cursor: pointer;
		transition: box-shadow 0.15s, transform 0.1s;
		background: var(--bs-body-bg);
		min-height: 120px;
		text-align: center;
	}
	.wizard-card:hover:not(:disabled) {
		box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12) !important;
		transform: translateY(-1px);
	}
	.wizard-card:disabled {
		opacity: 0.45;
		cursor: default;
	}
	.entity-logo {
		width: 64px;
		height: 64px;
		object-fit: contain;
	}
	.entity-logo-placeholder {
		width: 64px;
		height: 64px;
		display: flex;
		align-items: center;
		justify-content: center;
	}
</style>
