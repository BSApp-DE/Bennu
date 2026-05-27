<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { publicApi, type PublicRegion, type PublicVerein } from '$lib/api/public';
	import { Spinner, Alert, Icon } from '@sveltestrap/sveltestrap';
	import RegionTreeNode from '$lib/components/RegionTreeNode.svelte';

	interface RegionNode extends PublicRegion {
		children: RegionNode[];
		totalClubs: number;
	}

	let regionen = $state<PublicRegion[]>([]);
	let vereine = $state<PublicVerein[]>([]);
	let loading = $state(true);
	let error = $state('');
	let selectedRegionId = $state<number | null>(null);

	onMount(async () => {
		loading = true;
		error = '';
		try {
			[regionen, vereine] = await Promise.all([
				publicApi.listRegionen(),
				publicApi.listVereine()
			]);
		} catch {
			error = $_('vereine.error_load');
		} finally {
			loading = false;
		}
	});

	// Baum aus flacher Liste aufbauen
	function buildTree(flat: PublicRegion[], clubsByRegion: Map<number, number>): RegionNode[] {
		const byId = new Map<number, RegionNode>(
			flat.map((r) => ({ ...r, children: [], totalClubs: clubsByRegion.get(r.id) ?? 0 }))
				.map((r) => [r.id, r])
		);

		function calcTotal(node: RegionNode): number {
			const direct = clubsByRegion.get(node.id) ?? 0;
			const childTotal = node.children.reduce((sum, c) => sum + calcTotal(c), 0);
			node.totalClubs = direct + childTotal;
			return node.totalClubs;
		}

		const roots: RegionNode[] = [];
		for (const r of byId.values()) {
			if (r.parent_id === null) roots.push(r);
			else byId.get(r.parent_id)?.children.push(r);
		}
		roots.forEach(calcTotal);
		return roots;
	}

	// Alle Nachfahren-IDs einer Region ermitteln
	function collectIds(regionId: number, flat: PublicRegion[]): Set<number> {
		const ids = new Set<number>([regionId]);
		const stack = [regionId];
		while (stack.length) {
			const cur = stack.pop()!;
			flat.filter((r) => r.parent_id === cur).forEach((r) => {
				ids.add(r.id);
				stack.push(r.id);
			});
		}
		return ids;
	}

	const clubsByRegion = $derived(() => {
		const m = new Map<number, number>();
		for (const v of vereine) m.set(v.region_id, (m.get(v.region_id) ?? 0) + 1);
		return m;
	});

	const tree = $derived(buildTree(regionen, clubsByRegion()));

	const filteredVereine = $derived(
		selectedRegionId !== null
			? vereine.filter((v) => collectIds(selectedRegionId!, regionen).has(v.region_id))
			: []
	);

	const selectedRegionName = $derived(
		regionen.find((r) => r.id === selectedRegionId)?.name ?? null
	);
</script>

<svelte:head>
	<title>{$_('vereine.title')} – BSApp-Liga</title>
</svelte:head>

<div class="container-fluid py-4">
	<div class="row">
		<div class="col-12 mb-3">
			<h1 class="mb-1">{$_('vereine.title')}</h1>
			<p class="text-muted mb-0">{$_('vereine.subtitle')}</p>
		</div>
	</div>

	{#if error}
		<Alert color="danger">{error}</Alert>
	{:else if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<div class="row g-4">
			<!-- Region-Baum -->
			<div class="col-12 col-md-3 col-lg-2">
				<div class="card border-0 shadow-sm h-100">
					<div class="card-header bg-dark text-white fw-semibold py-2">
						<Icon name="geo-alt" class="me-1" />{$_('vereine.label_regionen')}
					</div>
					<div class="card-body p-2 overflow-auto region-tree-body">
						<ul class="list-unstyled mb-0">
							{#each tree as root (root.id)}
								<RegionTreeNode
									node={root}
									selectedId={selectedRegionId}
									onSelect={(id) => (selectedRegionId = id)}
								/>
							{/each}
						</ul>
					</div>
				</div>
			</div>

			<!-- Vereinskarten -->
			<div class="col-12 col-md-9 col-lg-10">
				{#if selectedRegionId === null}
					<div class="text-muted text-center py-5 d-flex flex-column align-items-center gap-2">
						<Icon name="arrow-left-circle" style="font-size: 2rem;" />
						<span>{$_('vereine.hint_select_region')}</span>
					</div>
				{:else if filteredVereine.length === 0}
					<p class="text-muted text-center py-4">{$_('vereine.no_clubs_in_region')}</p>
				{:else}
					<div class="mb-3 fw-semibold">
						{selectedRegionName}
						<span class="text-muted fw-normal ms-1">({filteredVereine.length} {$_('vereine.count_label')})</span>
					</div>
					<div class="row g-3">
						{#each filteredVereine.sort((a, b) => a.name.localeCompare(b.name)) as v (v.id)}
							<div class="col-6 col-sm-4 col-md-3 col-xl-2">
								<button
									type="button"
									class="card border-0 shadow-sm h-100 w-100 text-center verein-card p-0"
									onclick={() => goto(`/vereine/${v.id}`)}
								>
									<div class="card-body d-flex flex-column align-items-center justify-content-center gap-2 py-3 px-2">
										{#if v.logo_url}
											<img
												src={v.logo_url}
												alt={v.name}
												class="verein-logo"
											/>
										{:else}
											<div class="verein-logo-placeholder text-secondary">
												<Icon name="shield" style="font-size: 2.5rem;" />
											</div>
										{/if}
										<span class="fw-semibold small text-center lh-sm">{v.name}</span>
									</div>
								</button>
							</div>
						{/each}
					</div>
				{/if}
			</div>
		</div>
	{/if}
</div>

<style>
	.region-tree-body {
		max-height: calc(100vh - 220px);
	}
	.verein-card {
		cursor: pointer;
		transition: box-shadow 0.15s, transform 0.1s;
		background: white;
		min-height: 110px;
	}
	.verein-card:hover {
		box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12) !important;
		transform: translateY(-1px);
	}
	.verein-logo {
		width: 64px;
		height: 64px;
		object-fit: contain;
	}
	.verein-logo-placeholder {
		width: 64px;
		height: 64px;
		display: flex;
		align-items: center;
		justify-content: center;
	}
</style>
