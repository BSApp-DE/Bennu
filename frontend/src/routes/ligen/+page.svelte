<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { publicApi, type PublicLiga } from '$lib/api/public';
	import { selectedLiga } from '$lib/stores/selectedLiga.svelte';
	import { Spinner, Alert, Icon, Button } from '@sveltestrap/sveltestrap';

	// ── State ─────────────────────────────────────────────────────────────────
	let allLigen = $state<PublicLiga[]>([]);
	let loading = $state(true);
	let error = $state('');

	// Navigationspfad durch die Liga-Hierarchie (selectedPath)
	let ligaPath = $state<PublicLiga[]>([]);

	// Suchbegriff (nur aktiv wenn kein Pfad gewählt)
	let searchQuery = $state('');

	// ── Laden ────────────────────────────────────────────────────────────────
	onMount(async () => {
		try {
			allLigen = await publicApi.listLigen();
		} catch {
			error = $_('ligen_uebersicht.error_load');
		} finally {
			loading = false;
		}
	});

	// ── Hilfsfunktionen ──────────────────────────────────────────────────────

	function childrenOf(parentId: number | null): PublicLiga[] {
		return allLigen.filter((l) => l.uebergeordnete_liga_id === parentId);
	}

	function hasChildren(ligaId: number): boolean {
		return allLigen.some((l) => l.uebergeordnete_liga_id === ligaId);
	}

	// ── Navigation ───────────────────────────────────────────────────────────

	function selectLiga(liga: PublicLiga) {
		searchQuery = '';
		if (hasChildren(liga.id)) {
			ligaPath = [...ligaPath, liga];
		} else {
			// Blatt-Liga → direkt zur Detailseite
			selectedLiga.set(liga.id, liga.name);
			goto(`/ligen/${liga.id}`);
		}
	}

	function goBack() {
		ligaPath = ligaPath.slice(0, -1);
		searchQuery = '';
	}

	function goToBreadcrumb(index: number) {
		ligaPath = ligaPath.slice(0, index + 1);
		searchQuery = '';
	}

	function openDetail(liga: PublicLiga) {
		selectedLiga.set(liga.id, liga.name);
		goto(`/ligen/${liga.id}`);
	}

	// ── Sichtbare Karten je Ebene ────────────────────────────────────────────

	// Ebene 0: Roots (oder Kinder von ligaPath[0])
	// Ebene 1: Kinder von ligaPath[0] (wenn vorhanden)
	// Ebene 2: Kinder von ligaPath[1]
	// Ebene 3: Kinder von ligaPath[2]  ← nur wenn tief genug navigiert

	// Immer 3 Ebenen anzeigen:
	// section[0] = children of ligaPath[-3] (oder roots)
	// section[1] = children of ligaPath[-2] (wenn ligaPath.length >= 1)
	// section[2] = children of ligaPath[-1] (wenn ligaPath.length >= 2)
	// section[3] = active children (wenn ligaPath.length >= 3)

	// Einfacher: zeige immer Ebene 0..max(2, ligaPath.length)
	// mit Highlight auf dem jeweils ausgewählten Element

	const sections = $derived(() => {
		const q = searchQuery.trim().toLowerCase();
		if (q) {
			return []; // Suche hat eigene Darstellung
		}
		// Aufbau: immer Ebene 0 bis min(max-depth-with-content, max(ligaPath.length, 2))
		const result: { label: string; parent: PublicLiga | null; items: PublicLiga[]; selectedId: number | null }[] = [];

		// Ebene 0 immer
		result.push({
			label: $_('ligen_uebersicht.title'),
			parent: null,
			items: childrenOf(null),
			selectedId: ligaPath.length > 0 ? ligaPath[0].id : null,
		});

		// Weitere Ebenen: so viele wie nötig um ligaPath abzubilden + 2 vorgezeigte Ebenen
		const showUpTo = Math.max(ligaPath.length, 2);
		for (let i = 0; i < showUpTo; i++) {
			const parent = ligaPath[i] ?? null;
			if (!parent) break;
			const children = childrenOf(parent.id);
			if (children.length === 0) break;
			result.push({
				label: parent.name,
				parent,
				items: children,
				selectedId: ligaPath.length > i + 1 ? ligaPath[i + 1].id : null,
			});
		}

		return result.filter((s) => s.items.length > 0);
	});

	// Suchergebnisse
	const searchResults = $derived(() => {
		const q = searchQuery.trim().toLowerCase();
		if (!q) return [];
		return allLigen
			.filter((l) => l.name.toLowerCase().includes(q) || l.region_name.toLowerCase().includes(q))
			.sort((a, b) => a.name.localeCompare(b.name));
	});

	const isSearching = $derived(() => searchQuery.trim().length > 0);
</script>

<svelte:head>
	<title>{$_('ligen_uebersicht.title')} – BSApp-Liga</title>
</svelte:head>

<div class="container py-4">
	<h1 class="mb-1">{$_('ligen_uebersicht.title')}</h1>
	<p class="text-muted mb-4">{$_('ligen_uebersicht.subtitle')}</p>

	{#if error}
		<Alert color="danger">{error}</Alert>
	{:else if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}

		<!-- ── Suche ─────────────────────────────────────────────────────── -->
		<div class="mb-4" style="max-width: 420px;">
			<div class="input-group">
				<span class="input-group-text"><Icon name="search" /></span>
				<input
					type="search"
					class="form-control"
					placeholder={$_('ligen_uebersicht.search_placeholder')}
					bind:value={searchQuery}
				/>
			</div>
		</div>

		{#if isSearching()}
			<!-- ── Suchergebnisse ────────────────────────────────────────── -->
			{#if searchResults().length === 0}
				<p class="text-muted text-center py-4">{$_('ligen_uebersicht.no_results')}</p>
			{:else}
				<div class="row g-3">
					{#each searchResults() as liga (liga.id)}
						<div class="col-6 col-sm-4 col-md-3 col-xl-2">
							<div class="liga-card-wrap">
								<button
									type="button"
									class="wizard-card card border-0 shadow-sm h-100 w-100 p-0"
									onclick={() => selectLiga(liga)}
								>
									<div class="card-body d-flex flex-column align-items-center justify-content-center gap-2 py-3 px-2">
										{#if liga.logo_url}
											<img src={liga.logo_url} alt={liga.name} class="entity-logo" />
										{:else}
											<div class="entity-logo-placeholder text-secondary">
												<Icon name="trophy" style="font-size: 2.2rem;" />
											</div>
										{/if}
										<span class="fw-semibold small text-center lh-sm">{liga.name}</span>
										<span class="badge bg-secondary-subtle text-secondary-emphasis small">{liga.region_name}</span>
									</div>
								</button>
								<button
									type="button"
									class="detail-btn btn btn-sm btn-outline-primary w-100 mt-1"
									onclick={() => openDetail(liga)}
								>
									<Icon name="bar-chart-line" class="me-1" />{$_('ligen_uebersicht.details')}
								</button>
							</div>
						</div>
					{/each}
				</div>
			{/if}
		{:else}

			<!-- ── Breadcrumb ────────────────────────────────────────────── -->
			{#if ligaPath.length > 0}
				<div class="d-flex align-items-center gap-2 mb-4 flex-wrap">
					<Button color="outline-secondary" size="sm" onclick={goBack}>
						<Icon name="arrow-left" class="me-1" />{$_('ligen_uebersicht.zurueck')}
					</Button>

					<!-- Breadcrumb als Logo-Karten -->
					<div class="d-flex align-items-center gap-1 flex-wrap">
						<button
							type="button"
							class="breadcrumb-card btn p-0 border-0"
							onclick={() => { ligaPath = []; }}
						>
							<span class="breadcrumb-chip bg-secondary-subtle text-secondary rounded-2 px-2 py-1 small d-flex align-items-center gap-1">
								<Icon name="house" />
								{$_('ligen_uebersicht.alle_ligen')}
							</span>
						</button>
						{#each ligaPath as crumb, i (crumb.id)}
							<Icon name="chevron-right" class="text-muted" style="font-size: 0.75rem;" />
							{#if i < ligaPath.length - 1}
								<button
									type="button"
									class="breadcrumb-card btn p-0 border-0"
									onclick={() => goToBreadcrumb(i)}
								>
									<span class="breadcrumb-chip bg-secondary-subtle text-secondary rounded-2 px-2 py-1 small d-flex align-items-center gap-1">
										{#if crumb.logo_url}
											<img src={crumb.logo_url} alt={crumb.name} class="breadcrumb-logo" />
										{:else}
											<Icon name="trophy" style="font-size: 0.8rem;" />
										{/if}
										{crumb.name}
									</span>
								</button>
							{:else}
								<span class="breadcrumb-chip bg-primary-subtle text-primary-emphasis rounded-2 px-2 py-1 small d-flex align-items-center gap-1 fw-semibold">
									{#if crumb.logo_url}
										<img src={crumb.logo_url} alt={crumb.name} class="breadcrumb-logo" />
									{:else}
										<Icon name="trophy" style="font-size: 0.8rem;" />
									{/if}
									{crumb.name}
								</span>
							{/if}
						{/each}
					</div>
				</div>
			{/if}

			<!-- ── Kaskadierendes Ebenen-Layout ──────────────────────────── -->
			{#each sections() as section, sIdx (section.label + sIdx)}
				<div class="mb-5">
					<!-- Abschnitts-Header -->
					{#if sIdx > 0}
						<div class="d-flex align-items-center gap-2 mb-3">
							{#if section.parent?.logo_url}
								<img src={section.parent.logo_url} alt={section.parent.name} class="section-logo" />
							{:else}
								<Icon name="chevron-right" class="text-muted" />
							{/if}
							<h6 class="mb-0 text-muted fw-semibold small text-uppercase">
								{section.label}
							</h6>
							<hr class="flex-grow-1 my-0 opacity-25" />
						</div>
					{:else}
						<div class="d-flex align-items-center gap-2 mb-3">
							<h6 class="mb-0 text-muted fw-semibold small text-uppercase">{section.label}</h6>
							<hr class="flex-grow-1 my-0 opacity-25" />
						</div>
					{/if}

					<div class="row g-3">
						{#each section.items as liga (liga.id)}
							{@const isSelected = section.selectedId === liga.id}
							{@const lihaChildren = hasChildren(liga.id)}
							<div class="col-6 col-sm-4 col-md-3 col-xl-2">
								<div class="liga-card-wrap">
									<button
										type="button"
										class="wizard-card card border-0 shadow-sm h-100 w-100 p-0"
										class:selected={isSelected}
										onclick={() => selectLiga(liga)}
									>
										<div class="card-body d-flex flex-column align-items-center justify-content-center gap-2 py-3 px-2">
											{#if liga.logo_url}
												<img src={liga.logo_url} alt={liga.name} class="entity-logo" />
											{:else}
												<div class="entity-logo-placeholder text-secondary">
													<Icon name="trophy" style="font-size: 2.2rem;" />
												</div>
											{/if}
											<span class="fw-semibold small text-center lh-sm">{liga.name}</span>
											{#if lihaChildren}
												<span class="badge bg-secondary-subtle text-secondary-emphasis small">
													<Icon name="diagram-3" />
												</span>
											{/if}
										</div>
									</button>
									<!-- Detail-Button immer sichtbar -->
									<button
										type="button"
										class="detail-btn btn btn-sm btn-outline-primary w-100 mt-1"
										onclick={() => openDetail(liga)}
									>
										<Icon name="bar-chart-line" class="me-1" />{$_('ligen_uebersicht.details')}
									</button>
								</div>
							</div>
						{/each}
					</div>
				</div>
			{/each}

			{#if sections().length === 0 && !loading}
				<p class="text-muted text-center py-5">{$_('ligen_uebersicht.empty')}</p>
			{/if}

		{/if}
	{/if}
</div>

<style>
	.wizard-card {
		cursor: pointer;
		transition: box-shadow 0.15s, transform 0.1s;
		background: white;
		min-height: 120px;
		text-align: center;
	}
	.wizard-card:hover {
		box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12) !important;
		transform: translateY(-1px);
	}
	.wizard-card.selected {
		border: 2px solid var(--bs-primary) !important;
		box-shadow: 0 0 0 3px rgba(var(--bs-primary-rgb), 0.15) !important;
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
	.breadcrumb-chip {
		font-size: 0.78rem;
		line-height: 1.4;
		cursor: pointer;
		transition: opacity 0.12s;
		white-space: nowrap;
	}
	.breadcrumb-card:hover .breadcrumb-chip {
		opacity: 0.75;
	}
	.breadcrumb-logo {
		width: 16px;
		height: 16px;
		object-fit: contain;
	}
	.section-logo {
		width: 20px;
		height: 20px;
		object-fit: contain;
	}
	.liga-card-wrap {
		display: flex;
		flex-direction: column;
		height: 100%;
	}
	.detail-btn {
		font-size: 0.75rem;
		padding: 0.2rem 0.4rem;
		flex-shrink: 0;
	}
</style>
