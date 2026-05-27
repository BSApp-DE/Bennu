<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { publicApi, type PublicLiga } from '$lib/api/public';
	import { selectedLiga } from '$lib/stores/selectedLiga.svelte';
	import { Container, Spinner, Alert, Icon } from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';

	// ── Typen ─────────────────────────────────────────────────────────────────
	interface LigaNode extends PublicLiga {
		children: LigaNode[];
		depth: number;
	}

	// ── State ──────────────────────────────────────────────────────────────────
	let loading = $state(true);
	let error = $state('');
	let rootNodes = $state<LigaNode[]>([]);
	let expandedIds = $state(new Set<number>());

	// ── Baum aufbauen aus flacher Liste ───────────────────────────────────────
	function buildTree(ligen: PublicLiga[]): LigaNode[] {
		const map = new Map<number, LigaNode>();
		for (const l of ligen) {
			map.set(l.id, { ...l, children: [], depth: 0 });
		}
		const roots: LigaNode[] = [];
		for (const node of map.values()) {
			if (node.uebergeordnete_liga_id == null) {
				roots.push(node);
			} else {
				const parent = map.get(node.uebergeordnete_liga_id);
				if (parent) {
					parent.children.push(node);
				} else {
					roots.push(node);
				}
			}
		}
		assignDepths(roots, 0);
		return roots;
	}

	function assignDepths(nodes: LigaNode[], depth: number) {
		for (const n of nodes) {
			n.depth = depth;
			assignDepths(n.children, depth + 1);
		}
	}

	// ── Sichtbare Knoten (flache Liste für Rendering) ─────────────────────────
	function flatten(nodes: LigaNode[]): LigaNode[] {
		const result: LigaNode[] = [];
		for (const n of nodes) {
			result.push(n);
			if (n.children.length > 0 && expandedIds.has(n.id)) {
				result.push(...flatten(n.children));
			}
		}
		return result;
	}

	const visibleNodes = $derived(flatten(rootNodes));

	let allLigen = $state<PublicLiga[]>([]);

	const hasStoredLiga = $derived(selectedLiga.id !== null);

	// ── Initialisierung ───────────────────────────────────────────────────────
	onMount(async () => {
		loading = true;
		try {
			allLigen = await publicApi.listLigen();
			const tree = buildTree(allLigen);
			rootNodes = tree;
			expandedIds = new Set(tree.map((n) => n.id));
		} catch {
			error = $_('ligen_uebersicht.error_load');
		} finally {
			loading = false;
		}
	});

	// ── Interaktion ───────────────────────────────────────────────────────────
	function toggle(id: number) {
		const next = new Set(expandedIds);
		if (next.has(id)) {
			next.delete(id);
		} else {
			next.add(id);
		}
		expandedIds = next;
	}

	function clearLiga() {
		selectedLiga.clear();
	}

	function openDetail(id: number) {
		const liga = allLigen.find((l) => l.id === id);
		if (liga) selectedLiga.set(id, liga.name);
		goto(`/ligen/${id}`);
	}

	function openTabelle(id: number) {
		const liga = allLigen.find((l) => l.id === id);
		if (liga) selectedLiga.set(id, liga.name);
		goto(`/tabelle?liga=${id}`);
	}
</script>

<Container class="py-4" style="max-width:700px">
	<Breadcrumb items={[{ label: $_('ligen_uebersicht.title') }]} />
	<div class="d-flex align-items-start justify-content-between flex-wrap gap-2 mb-4">
		<div>
			<h1 class="h4 mb-1">{$_('ligen_uebersicht.title')}</h1>
			<p class="text-muted mb-0">{$_('ligen_uebersicht.subtitle')}</p>
		</div>
		{#if hasStoredLiga}
			<button
				type="button"
				class="btn btn-outline-secondary btn-sm flex-shrink-0"
				onclick={clearLiga}
			>
				<Icon name="x-circle" class="me-1" />{$_('ligen_uebersicht.liga_vergessen')}
			</button>
		{/if}
	</div>

	{#if error}
		<Alert color="danger">{error}</Alert>
	{/if}

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if rootNodes.length === 0}
		<p class="text-muted text-center py-5">{$_('ligen_uebersicht.empty')}</p>
	{:else}
		<div class="liga-tree card shadow-sm border-0">
			{#each visibleNodes as node (node.id)}
				{@const hasChildren = node.children.length > 0}
				{@const isExpanded = expandedIds.has(node.id)}
				{@const isRoot = node.depth === 0}
				<div
					class="liga-tree-row d-flex align-items-center gap-2 px-3"
					class:liga-tree-row--root={isRoot}
					class:liga-tree-row--child={!isRoot}
					style="padding-left: calc({node.depth} * 1.75rem + 0.75rem)"
				>
					<!-- Expand/Collapse toggle -->
					{#if hasChildren}
						<button
							type="button"
							class="btn btn-link p-0 liga-tree-toggle text-secondary"
							onclick={() => toggle(node.id)}
							aria-label={isExpanded
								? $_('ligen_uebersicht.collapse')
								: $_('ligen_uebersicht.expand')}
						>
							<Icon name={isExpanded ? 'chevron-down' : 'chevron-right'} />
						</button>
					{:else}
						<span class="liga-tree-toggle-placeholder"></span>
					{/if}

					<!-- Liga-Name & Info -->
					<button
						type="button"
						class="liga-tree-label btn btn-link p-0 text-start text-decoration-none flex-grow-1"
						onclick={() => openDetail(node.id)}
					>
						<span class="liga-name" class:fw-semibold={isRoot}>{node.name}</span>
						{#if isRoot}
							<br />
							<small class="text-muted">
								<Icon name="geo-alt" class="me-1" />{node.region_name}
								<span class="mx-1">·</span>
								<Icon name="bullseye" class="me-1" />{node.disziplin_name}
							</small>
						{:else}
							<small class="text-muted ms-2">{node.disziplin_name}</small>
						{/if}
					</button>

					<!-- Buttons: Detail + Tabelle -->
					<div class="d-flex gap-1 flex-shrink-0">
						<button
							type="button"
							class="btn btn-sm btn-outline-secondary liga-tree-action"
							onclick={() => openDetail(node.id)}
							title={$_('ligen_uebersicht.details')}
						>
							<Icon name="info-circle" class="d-sm-none" />
							<span class="d-none d-sm-inline">{$_('ligen_uebersicht.details')}</span>
						</button>
						<button
							type="button"
							class="btn btn-sm btn-outline-primary liga-tree-action"
							onclick={() => openTabelle(node.id)}
							title={$_('ligen_uebersicht.zur_tabelle')}
						>
							<Icon name="bar-chart-line" class="d-sm-none" />
							<span class="d-none d-sm-inline">{$_('ligen_uebersicht.zur_tabelle')}</span>
						</button>
					</div>
				</div>
			{/each}
		</div>
	{/if}
</Container>

<style>
	.liga-tree-row {
		min-height: 52px;
		border-bottom: 1px solid var(--bs-border-color-translucent);
		transition: background-color 0.12s;
	}
	.liga-tree-row:last-child {
		border-bottom: none;
	}
	.liga-tree-row--root {
		min-height: 62px;
		background-color: rgba(0, 0, 0, 0.02);
	}
	.liga-tree-row:hover {
		background-color: rgba(var(--bs-primary-rgb), 0.05);
	}
	.liga-tree-toggle {
		width: 1.75rem;
		height: 1.75rem;
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
		border-radius: 4px;
	}
	.liga-tree-toggle:hover {
		background-color: rgba(0, 0, 0, 0.08);
	}
	.liga-tree-toggle-placeholder {
		width: 1.75rem;
		flex-shrink: 0;
	}
	.liga-tree-label {
		color: inherit;
		line-height: 1.3;
	}
	.liga-tree-label:hover .liga-name {
		color: var(--bs-primary);
	}
	.liga-name {
		transition: color 0.12s;
	}
	.liga-tree-action {
		white-space: nowrap;
	}
</style>
