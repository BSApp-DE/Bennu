<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { publicApi, type PublicLiga } from '$lib/api/public';
	import { Container, Spinner, Icon, Button } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';

	// ── State ─────────────────────────────────────────────────────────────────
	let allLigen = $state<PublicLiga[]>([]);
	let loading = $state(true);

	// Navigationspfad durch die Liga-Hierarchie (selectedPath)
	let ligaPath = $state<PublicLiga[]>([]);

	// Suchbegriff (nur aktiv wenn kein Pfad gewählt)
	let searchQuery = $state('');

	// ── Laden ────────────────────────────────────────────────────────────────
	onMount(async () => {
		try {
			allLigen = await publicApi.listLigen();
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});

	// ── Hilfsfunktionen ──────────────────────────────────────────────────────

	function normalize(name: string): string {
		return name.trim().toLowerCase();
	}

	const DEFAULT_DISZIPLIN = 'recurve';

	// Feste Reihenfolge der Haupt-Disziplinen, danach alle übrigen alphabetisch
	const DISZIPLIN_REIHENFOLGE = ['recurve', 'compound', 'blankbogen', 'recurve sommer'];

	function disziplinRang(name: string): number {
		const idx = DISZIPLIN_REIHENFOLGE.indexOf(normalize(name));
		return idx === -1 ? DISZIPLIN_REIHENFOLGE.length : idx;
	}

	// Disziplin-Tabs: distinkte Disziplinen der Root-Ligen (Originalschreibweise, alphabetisch)
	const disziplinen = $derived.by(() => {
		const byKey = new Map<string, string>();
		for (const l of allLigen) {
			if (l.parent_league_id !== null) continue;
			const key = normalize(l.discipline_name);
			if (!byKey.has(key)) byKey.set(key, l.discipline_name.trim());
		}
		return [...byKey.values()].sort(
			(a, b) => disziplinRang(a) - disziplinRang(b) || a.localeCompare(b)
		);
	});

	// Aktive Disziplin: ?disziplin= (case-insensitive) → Recurve → erster Tab
	const selectedDisziplin = $derived.by(() => {
		const param = $page.url.searchParams.get('disziplin');
		if (param) {
			const match = disziplinen.find((d) => normalize(d) === normalize(param));
			if (match) return match;
		}
		return disziplinen.find((d) => normalize(d) === DEFAULT_DISZIPLIN) ?? disziplinen[0] ?? null;
	});

	let disziplinNav = $state<HTMLElement | null>(null);

	// Aktiven Reiter ins Sichtfeld scrollen (Mobile, horizontal scrollbare Leiste)
	$effect(() => {
		void selectedDisziplin;
		if (!disziplinNav) return;
		disziplinNav
			.querySelector<HTMLElement>('.nav-link.active')
			?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' });
	});

	function selectDisziplin(name: string) {
		ligaPath = [];
		const url = new URL($page.url);
		url.searchParams.set('disziplin', name);
		goto(url, { replaceState: true, keepFocus: true, noScroll: true });
	}

	function childrenOf(parentId: number | null): PublicLiga[] {
		const children = allLigen.filter((l) => l.parent_league_id === parentId);
		if (parentId !== null || selectedDisziplin === null) return children;
		const key = normalize(selectedDisziplin);
		return children.filter((l) => normalize(l.discipline_name) === key);
	}

	function hasChildren(ligaId: number): boolean {
		return allLigen.some((l) => l.parent_league_id === ligaId);
	}

	// ── Navigation ───────────────────────────────────────────────────────────

	function selectLiga(liga: PublicLiga, depth: number = 0) {
		searchQuery = '';
		if (hasChildren(liga.id)) {
			if (ligaPath[depth]?.id === liga.id) {
				// Bereits aufgeklappt → zweiter Klick öffnet die Detailseite
				goto(`/ligen/${liga.id}`);
			} else {
				ligaPath = [...ligaPath.slice(0, depth), liga];
			}
		} else {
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
		const result: {
			label: string;
			parent: PublicLiga | null;
			items: PublicLiga[];
			selectedId: number | null;
		}[] = [];

		// Ebene 0 immer
		result.push({
			label: $_('ligen_uebersicht.title'),
			parent: null,
			items: childrenOf(null),
			selectedId: ligaPath.length > 0 ? ligaPath[0].id : null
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
				selectedId: ligaPath.length > i + 1 ? ligaPath[i + 1].id : null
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
	<title>{$_('ligen_uebersicht.title')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<h1 class="mb-1">{$_('ligen_uebersicht.title')}</h1>
	<p class="text-muted mb-4">{$_('ligen_uebersicht.subtitle')}</p>

	{#if loading}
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

		{#if !isSearching() && disziplinen.length > 1}
			<!-- ── Disziplin-Tabs ────────────────────────────────────────────── -->
			<ul
				class="nav nav-tabs tab-scroll mb-4"
				aria-label={$_('ligen_uebersicht.disziplin_tabs')}
				bind:this={disziplinNav}
			>
				{#each disziplinen as d (d)}
					<li class="nav-item">
						<button
							type="button"
							class="nav-link"
							class:active={d === selectedDisziplin}
							onclick={() => selectDisziplin(d)}
						>
							{d}
						</button>
					</li>
				{/each}
			</ul>
		{/if}

		{#if isSearching()}
			<!-- ── Suchergebnisse ────────────────────────────────────────── -->
			{#if searchResults().length === 0}
				<p class="text-muted text-center py-4">{$_('ligen_uebersicht.no_results')}</p>
			{:else}
				<div class="row g-3">
					{#each searchResults() as liga (liga.id)}
						<div class="col-6 col-sm-4 col-md-3 col-xl-2">
							<button
								type="button"
								class="wizard-card card border-0 shadow-sm w-100 p-0"
								title={$_('ligen_uebersicht.details_anzeigen')}
								onclick={() => goto(`/ligen/${liga.id}`)}
							>
								<div
									class="card-body d-flex flex-column align-items-center justify-content-center gap-2 py-3 px-2"
								>
									{#if liga.logo_url}
										<img src={liga.logo_url} alt={liga.name} class="entity-logo logo-surface" />
									{:else}
										<div class="entity-logo-placeholder text-secondary">
											<Icon name="trophy" style="font-size: 2.2rem;" />
										</div>
									{/if}
									<span class="fw-semibold small text-center lh-sm">{liga.name}</span>
									<span class="badge bg-secondary-subtle text-secondary-emphasis small"
										>{liga.region_name}</span
									>
								</div>
							</button>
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
							onclick={() => {
								ligaPath = [];
							}}
						>
							<span
								class="breadcrumb-chip bg-secondary-subtle text-secondary rounded-2 px-2 py-1 small d-flex align-items-center gap-1"
							>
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
									<span
										class="breadcrumb-chip bg-secondary-subtle text-secondary rounded-2 px-2 py-1 small d-flex align-items-center gap-1"
									>
										{#if crumb.logo_url}
											<img
												src={crumb.logo_url}
												alt={crumb.name}
												class="breadcrumb-logo logo-surface logo-surface-xs"
											/>
										{:else}
											<Icon name="trophy" style="font-size: 0.8rem;" />
										{/if}
										{crumb.name}
									</span>
								</button>
							{:else}
								<span
									class="breadcrumb-chip bg-primary-subtle text-primary-emphasis rounded-2 px-2 py-1 small d-flex align-items-center gap-1 fw-semibold"
								>
									{#if crumb.logo_url}
										<img
											src={crumb.logo_url}
											alt={crumb.name}
											class="breadcrumb-logo logo-surface logo-surface-xs"
										/>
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
								<img
									src={section.parent.logo_url}
									alt={section.parent.name}
									class="section-logo logo-surface logo-surface-xs"
								/>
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
							{@const ligaHasChildren = hasChildren(liga.id)}
							{@const willOpenDetail = !ligaHasChildren || isSelected}
							<div class="col-6 col-sm-4 col-md-3 col-xl-2">
								<button
									type="button"
									class="wizard-card card border-0 shadow-sm w-100 p-0"
									class:selected={isSelected}
									title={willOpenDetail
										? $_('ligen_uebersicht.details_anzeigen')
										: $_('ligen_uebersicht.unterligen_anzeigen')}
									onclick={() => selectLiga(liga, sIdx)}
								>
									<div
										class="card-body d-flex flex-column align-items-center justify-content-center gap-2 py-3 px-2"
									>
										{#if liga.logo_url}
											<img src={liga.logo_url} alt={liga.name} class="entity-logo logo-surface" />
										{:else}
											<div class="entity-logo-placeholder text-secondary">
												<Icon name="trophy" style="font-size: 2.2rem;" />
											</div>
										{/if}
										<span class="fw-semibold small text-center lh-sm">{liga.name}</span>
										{#if ligaHasChildren}
											{#if isSelected}
												<span class="badge bg-primary-subtle text-primary-emphasis small">
													<Icon name="arrow-right-circle" />
												</span>
											{:else}
												<span class="badge bg-secondary-subtle text-secondary-emphasis small">
													<Icon name="diagram-3" />
												</span>
											{/if}
										{:else}
											<span class="badge bg-secondary-subtle text-secondary-emphasis small">
												<Icon name="bar-chart-line" />
											</span>
										{/if}
									</div>
								</button>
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
</Container>

<style>
	/* Horizontal scrollbare Reiter-Leiste — kein Umbruch auf Mobile */
	.tab-scroll {
		flex-wrap: nowrap;
		overflow-x: auto;
		-webkit-overflow-scrolling: touch;
		scrollbar-width: none;
	}
	.tab-scroll::-webkit-scrollbar {
		display: none;
	}
	.tab-scroll :global(.nav-link) {
		white-space: nowrap;
	}
	.wizard-card {
		cursor: pointer;
		transition:
			box-shadow 0.15s,
			transform 0.1s;
		background: var(--bs-body-bg);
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
</style>
