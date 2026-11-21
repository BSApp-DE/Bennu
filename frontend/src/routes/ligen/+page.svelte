<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount, untrack } from 'svelte';
	import { SvelteMap, SvelteSet } from 'svelte/reactivity';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { publicApi, type PublicLiga } from '$lib/api/public';
	import { Container, Spinner, Icon } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import LigaTree from '$lib/components/LigaTree.svelte';
	import LigaDetail from '$lib/components/LigaDetail.svelte';
	import {
		ancestorChain,
		buildChildrenIndex,
		flattenTree,
		normalizeName,
		type TreeRow
	} from '$lib/ligen/tree';

	const DESKTOP_QUERY = '(min-width: 992px)';
	const SIDEBAR_KEY = 'ligen.sidebarCollapsed';

	// ── State ─────────────────────────────────────────────────────────────────
	let allLigen = $state<PublicLiga[]>([]);
	let loading = $state(true);
	let searchQuery = $state('');
	const expanded = new SvelteSet<number>();
	let isDesktop = $state(false);
	let sidebarCollapsed = $state(false);

	onMount(() => {
		try {
			sidebarCollapsed = localStorage.getItem(SIDEBAR_KEY) === '1';
		} catch {
			/* localStorage nicht verfügbar → Standard (ausgeklappt) */
		}

		let cleanup: (() => void) | undefined;
		if (typeof window.matchMedia === 'function') {
			const mql = window.matchMedia(DESKTOP_QUERY);
			isDesktop = mql.matches;
			const onChange = (e: MediaQueryListEvent) => (isDesktop = e.matches);
			mql.addEventListener?.('change', onChange);
			cleanup = () => mql.removeEventListener?.('change', onChange);
		}

		(async () => {
			try {
				allLigen = await publicApi.listLigen();
			} catch (e) {
				toastFromError(e);
			} finally {
				loading = false;
			}
		})();

		return cleanup;
	});

	function toggleSidebar() {
		sidebarCollapsed = !sidebarCollapsed;
		try {
			localStorage.setItem(SIDEBAR_KEY, sidebarCollapsed ? '1' : '0');
		} catch {
			/* ignorieren */
		}
	}

	// ── URL-State: ?liga= &tab= &disziplin= ───────────────────────────────────
	const selectedId = $derived.by(() => {
		const raw = $page.url.searchParams.get('liga');
		const id = raw === null ? NaN : Number(raw);
		return Number.isInteger(id) && allLigen.some((l) => l.id === id) ? id : null;
	});
	const activeTab = $derived($page.url.searchParams.get('tab') ?? 'uebersicht');

	const DEFAULT_DISZIPLIN = 'recurve';

	// Feste Reihenfolge der Haupt-Disziplinen, danach alle übrigen alphabetisch
	const DISZIPLIN_REIHENFOLGE = ['recurve', 'compound', 'blankbogen', 'recurve sommer'];

	function disziplinRang(name: string): number {
		const idx = DISZIPLIN_REIHENFOLGE.indexOf(normalizeName(name));
		return idx === -1 ? DISZIPLIN_REIHENFOLGE.length : idx;
	}

	const childrenIndex = $derived(buildChildrenIndex(allLigen));

	// Disziplin-Tabs: distinkte Disziplinen der Root-Ligen (Originalschreibweise)
	const disziplinen = $derived.by(() => {
		const byKey = new SvelteMap<string, string>();
		for (const l of allLigen) {
			if (l.parent_league_id !== null) continue;
			const key = normalizeName(l.discipline_name);
			if (!byKey.has(key)) byKey.set(key, l.discipline_name.trim());
		}
		return [...byKey.values()].sort(
			(a, b) => disziplinRang(a) - disziplinRang(b) || a.localeCompare(b)
		);
	});

	// Aktive Disziplin: ?disziplin= → Disziplin der gewählten Liga → Recurve → erster Tab
	const selectedDisziplin = $derived.by(() => {
		const param = $page.url.searchParams.get('disziplin');
		if (param) {
			const match = disziplinen.find((d) => normalizeName(d) === normalizeName(param));
			if (match) return match;
		}
		if (selectedId !== null) {
			const root = ancestorChain(allLigen, selectedId)[0];
			const match =
				root && disziplinen.find((d) => normalizeName(d) === normalizeName(root.discipline_name));
			if (match) return match;
		}
		return (
			disziplinen.find((d) => normalizeName(d) === DEFAULT_DISZIPLIN) ?? disziplinen[0] ?? null
		);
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

	function updateUrl(mutate: (params: URLSearchParams) => void) {
		const url = new URL($page.url);
		mutate(url.searchParams);
		// eslint-disable-next-line svelte/no-navigation-without-resolve -- Query-Update auf aktueller Route
		goto(url, { replaceState: true, keepFocus: true, noScroll: true });
	}

	function selectDisziplin(name: string) {
		expanded.clear();
		updateUrl((p) => {
			p.set('disziplin', name);
			p.delete('liga');
			p.delete('tab');
		});
	}

	// Deep-Link / Auswahl: nur den Zweig der gewählten Liga offen halten (alle anderen zu).
	// Hängt bewusst nur an selectedId/allLigen — manuelles Auf-/Zuklappen bleibt unberührt.
	$effect(() => {
		const id = selectedId;
		if (id === null) return;
		const chain = ancestorChain(allLigen, id);
		untrack(() => openBranch(chain.map((l) => l.id)));
	});

	function openBranch(ids: number[]) {
		expanded.clear();
		for (const id of ids) expanded.add(id);
	}

	// ── Baum ──────────────────────────────────────────────────────────────────
	const roots = $derived.by(() => {
		const list = childrenIndex.get(null) ?? [];
		if (selectedDisziplin === null) return list;
		const key = normalizeName(selectedDisziplin);
		return list.filter((l) => normalizeName(l.discipline_name) === key);
	});

	const rows = $derived(flattenTree(roots, childrenIndex, expanded));

	const searchResults = $derived.by(() => {
		const q = searchQuery.trim().toLowerCase();
		if (!q) return [];
		return allLigen
			.filter((l) => l.name.toLowerCase().includes(q) || l.region_name.toLowerCase().includes(q))
			.sort((a, b) => a.name.localeCompare(b.name));
	});
	const isSearching = $derived(searchQuery.trim().length > 0);

	const searchRows = $derived<TreeRow[]>(
		searchResults.map((liga) => ({ liga, depth: 0, hasChildren: false, expanded: false }))
	);

	// Akkordeon: Aufklappen schließt alle anderen Zweige, Zuklappen schließt auch die Unterligen.
	function toggle(id: number) {
		if (expanded.has(id)) {
			const stack = [id];
			while (stack.length) {
				const cur = stack.pop()!;
				expanded.delete(cur);
				for (const kid of childrenIndex.get(cur) ?? []) stack.push(kid.id);
			}
		} else {
			openBranch(ancestorChain(allLigen, id).map((l) => l.id));
		}
	}

	function selectLiga(id: number) {
		updateUrl((p) => p.set('liga', String(id)));
	}

	function activate(row: TreeRow) {
		const liga = row.liga;
		if (isDesktop) {
			if (isSearching) searchQuery = '';
			selectLiga(liga.id);
			if (row.hasChildren) toggle(liga.id);
		} else if (row.hasChildren) {
			toggle(liga.id);
		} else {
			// eslint-disable-next-line svelte/no-navigation-without-resolve
			goto(`/ligen/${liga.id}`);
		}
	}

	function setTab(tab: string) {
		updateUrl((p) => p.set('tab', tab));
	}

	function clearSelection() {
		updateUrl((p) => {
			p.delete('liga');
			p.delete('tab');
		});
	}

	const crumbs = $derived(selectedId === null ? [] : ancestorChain(allLigen, selectedId));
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
		<div class="ligen-layout d-lg-flex align-items-start gap-4">
			<!-- ── Seitennavigation (Baum) ──────────────────────────────── -->
			<aside class="sidebar" class:collapsed={isDesktop && sidebarCollapsed}>
				{#if isDesktop}
					<div class="d-flex justify-content-end mb-2">
						<button
							type="button"
							class="btn btn-outline-secondary btn-sm"
							aria-expanded={!sidebarCollapsed}
							aria-label={sidebarCollapsed
								? $_('ligen_uebersicht.sidebar_einblenden')
								: $_('ligen_uebersicht.sidebar_ausblenden')}
							title={sidebarCollapsed
								? $_('ligen_uebersicht.sidebar_einblenden')
								: $_('ligen_uebersicht.sidebar_ausblenden')}
							onclick={toggleSidebar}
						>
							<Icon name="layout-sidebar-inset" />
						</button>
					</div>
				{/if}

				{#if isDesktop && sidebarCollapsed}
					<div class="d-flex flex-column align-items-center gap-2 rail">
						{#each roots as liga (liga.id)}
							<button
								type="button"
								class="btn btn-link p-1"
								title={liga.name}
								aria-label={liga.name}
								onclick={toggleSidebar}
							>
								{#if liga.logo_url}
									<img src={liga.logo_url} alt="" class="rail-logo logo-surface" />
								{:else}
									<Icon name="trophy" class="text-secondary" />
								{/if}
							</button>
						{/each}
					</div>
				{:else}
					<div class="input-group mb-3">
						<span class="input-group-text"><Icon name="search" /></span>
						<input
							type="search"
							class="form-control"
							placeholder={$_('ligen_uebersicht.search_placeholder')}
							bind:value={searchQuery}
						/>
					</div>

					{#if !isSearching && disziplinen.length > 1}
						<ul
							class="nav nav-tabs tab-scroll mb-3"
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

					<div class="tree-scroll card shadow-sm border-0">
						{#if isSearching}
							{#if searchRows.length === 0}
								<p class="text-muted text-center py-4 mb-0">{$_('ligen_uebersicht.no_results')}</p>
							{:else}
								<LigaTree
									rows={searchRows}
									{selectedId}
									showRegion
									onToggle={toggle}
									onActivate={activate}
								/>
							{/if}
						{:else if rows.length === 0}
							<p class="text-muted text-center py-5 mb-0">{$_('ligen_uebersicht.empty')}</p>
						{:else}
							<LigaTree {rows} {selectedId} onToggle={toggle} onActivate={activate} />
						{/if}
					</div>
				{/if}
			</aside>

			<!-- ── Detailpanel (nur Desktop) ───────────────────────────── -->
			{#if isDesktop}
				<section class="detail-panel flex-grow-1 min-w-0">
					{#if selectedId === null}
						<div class="card shadow-sm border-0">
							<div class="card-body text-center text-muted py-5">
								<Icon name="list-ul" class="d-block mx-auto mb-3" style="font-size: 3rem;" />
								<h2 class="h5">{$_('ligen_uebersicht.placeholder_titel')}</h2>
								<p class="mb-0">{$_('ligen_uebersicht.placeholder_text')}</p>
							</div>
						</div>
					{:else}
						<nav aria-label="breadcrumb" class="mb-3">
							<ol class="breadcrumb mb-0">
								<li class="breadcrumb-item">
									<button type="button" class="btn btn-link p-0" onclick={clearSelection}>
										<Icon name="house" class="me-1" />{$_('ligen_uebersicht.alle_ligen')}
									</button>
								</li>
								{#each crumbs as crumb, i (crumb.id)}
									{#if i === crumbs.length - 1}
										<li class="breadcrumb-item active" aria-current="page">{crumb.name}</li>
									{:else}
										<li class="breadcrumb-item">
											<button
												type="button"
												class="btn btn-link p-0"
												onclick={() => selectLiga(crumb.id)}
											>
												{crumb.name}
											</button>
										</li>
									{/if}
								{/each}
							</ol>
						</nav>
						<div class="card shadow-sm border-0">
							<div class="card-body">
								<LigaDetail
									ligaId={selectedId}
									tab={activeTab}
									onTabChange={setTab}
									onSelectLiga={selectLiga}
									embedded
								/>
							</div>
						</div>
					{/if}
				</section>
			{/if}
		</div>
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
	.min-w-0 {
		min-width: 0;
	}
	.rail-logo {
		width: 32px;
		height: 32px;
		object-fit: contain;
	}
	@media (min-width: 992px) {
		.sidebar {
			width: 360px;
			flex: none;
			position: sticky;
			top: 1rem;
			transition: width 0.15s;
		}
		.sidebar.collapsed {
			width: 56px;
		}
		.tree-scroll {
			max-height: calc(100vh - 14rem);
			overflow-y: auto;
		}
	}
</style>
