<script module lang="ts">
	export interface Column {
		key: string;
		label: string;
		/** false = diese Spalte nie sortierbar, unabhängig vom table-prop */
		sortable?: boolean;
		/** Gibt den Suchwert einer Zelle zurück (default: String(value)) */
		render?: (value: unknown, row: unknown) => string;
		class?: string;
		headerClass?: string;
	}
</script>

<script lang="ts" generics="T extends object">
	import type { Snippet } from 'svelte';
	import { _ } from 'svelte-i18n';
	import { Icon } from '@sveltestrap/sveltestrap';
	import { browser } from '$app/environment';

	let {
		data,
		columns,
		sortable = true,
		filterable = true,
		paginated = true,
		pageSize: initialPageSize = 10,
		persistKey,
		cell,
		actions,
		actionsLabel,
		card = true
	}: {
		data: T[];
		columns: Column[];
		/** Sortierung global an/aus */
		sortable?: boolean;
		/** Suchfeld an/aus */
		filterable?: boolean;
		/** Paginierung an/aus */
		paginated?: boolean;
		pageSize?: number;
		/** Wenn gesetzt: Seite + Seitengröße werden unter diesem Schlüssel in
		 * sessionStorage gemerkt und beim erneuten Mounten wiederhergestellt
		 * (z.B. nach Editieren + Zurücknavigieren). Muss pro Seite eindeutig
		 * sein, falls mehrere DataTables auf derselben Route gerendert werden. */
		persistKey?: string;
		/** Snippet für custom Zellen-Rendering: (row, columnKey) */
		cell?: Snippet<[T, string]>;
		/** Snippet für die Actions-Spalte ganz rechts: (row) */
		actions?: Snippet<[T]>;
		actionsLabel?: string;
		/** Tabelle in eine Card fassen (Standard). Auf false setzen, wenn die DataTable
		 * bereits in einer Card steht. */
		card?: boolean;
	} = $props();

	const PAGE_SIZE_OPTIONS = [10, 25, 50, 100];

	function loadPersisted(): { page: number; pageSize: number } | null {
		if (!persistKey || !browser) return null;
		try {
			const raw = sessionStorage.getItem(`datatable:${persistKey}`);
			return raw ? JSON.parse(raw) : null;
		} catch {
			return null;
		}
	}

	const persisted = loadPersisted();

	let filterText = $state('');
	let sortKey = $state('');
	let sortDir = $state<'asc' | 'desc'>('asc');
	let currentPage = $state(persisted?.page ?? 1);
	let pageSize = $state(persisted?.pageSize ?? initialPageSize);

	function cellText(row: T, col: Column): string {
		const val = (row as Record<string, unknown>)[col.key];
		return col.render ? col.render(val, row) : String(val ?? '');
	}

	const filtered = $derived.by(() => {
		if (!filterable || !filterText.trim()) return data;
		const term = filterText.trim().toLowerCase();
		return data.filter((row) =>
			columns.some((col) => cellText(row, col).toLowerCase().includes(term))
		);
	});

	const sorted = $derived.by(() => {
		if (!sortable || !sortKey) return filtered;
		const col = columns.find((c) => c.key === sortKey)!;
		return [...filtered].sort((a, b) => {
			const cmp = cellText(a, col).localeCompare(cellText(b, col), undefined, {
				numeric: true,
				sensitivity: 'base'
			});
			return sortDir === 'asc' ? cmp : -cmp;
		});
	});

	const totalItems = $derived(sorted.length);
	const totalPages = $derived(paginated ? Math.max(1, Math.ceil(totalItems / pageSize)) : 1);
	const page = $derived(Math.min(currentPage, totalPages));

	const paged = $derived.by(() => {
		if (!paginated) return sorted;
		const start = (page - 1) * pageSize;
		return sorted.slice(start, start + pageSize);
	});

	const showFrom = $derived(totalItems === 0 ? 0 : (page - 1) * pageSize + 1);
	const showTo = $derived(Math.min(page * pageSize, totalItems));

	// Seite zurücksetzen bei Filter- oder Größenänderung - nicht beim
	// allerersten Lauf (Mount), sonst würde eine aus sessionStorage
	// wiederhergestellte Seite sofort wieder auf 1 überschrieben.
	let didSkipInitialReset = false;
	$effect(() => {
		filterText;
		pageSize;
		if (!didSkipInitialReset) {
			didSkipInitialReset = true;
			return;
		}
		currentPage = 1;
	});

	// Seite + Seitengröße merken, solange persistKey gesetzt ist.
	$effect(() => {
		if (!persistKey || !browser) return;
		sessionStorage.setItem(
			`datatable:${persistKey}`,
			JSON.stringify({ page: currentPage, pageSize })
		);
	});

	function toggleSort(key: string, colSortable: boolean | undefined) {
		if (!sortable || colSortable === false) return;
		if (sortKey === key) {
			sortDir = sortDir === 'asc' ? 'desc' : 'asc';
		} else {
			sortKey = key;
			sortDir = 'asc';
		}
		currentPage = 1;
	}
</script>

<!-- Filter + Seitengrößenauswahl -->
{#if filterable || paginated}
	<div class="d-flex justify-content-between align-items-center mb-2 gap-2 flex-wrap">
		{#if filterable}
			<div class="input-group input-group-sm" style="max-width:280px">
				<span class="input-group-text"><Icon name="search" /></span>
				<input
					type="search"
					class="form-control"
					placeholder={$_('datatable.filter_placeholder')}
					bind:value={filterText}
				/>
			</div>
		{:else}
			<div></div>
		{/if}

		{#if paginated}
			<div class="d-flex align-items-center gap-2">
				<select class="form-select form-select-sm" style="width:auto" bind:value={pageSize}>
					{#each PAGE_SIZE_OPTIONS as opt (opt)}
						<option value={opt}>{opt}</option>
					{/each}
				</select>
				<span class="text-muted small text-nowrap">{$_('datatable.per_page')}</span>
			</div>
		{/if}
	</div>
{/if}

{#snippet tableEl()}
	<div class="table-responsive">
		<table class="table table-striped table-hover align-middle mb-0">
			<thead>
				<tr>
					{#each columns as col (col.key)}
						{@const isSortable = sortable && col.sortable !== false}
						<th
							class={col.headerClass ?? ''}
							style={isSortable ? 'cursor:pointer; user-select:none' : ''}
							onclick={() => toggleSort(col.key, col.sortable)}
						>
							{col.label}
							{#if isSortable}
								{#if sortKey === col.key}
									<Icon
										name={sortDir === 'asc' ? 'sort-up' : 'sort-down'}
										class="ms-1 text-primary"
									/>
								{:else}
									<Icon name="sort" class="ms-1 text-muted opacity-50" />
								{/if}
							{/if}
						</th>
					{/each}
					{#if actions}
						<th class="text-end">{actionsLabel ?? $_('datatable.actions')}</th>
					{/if}
				</tr>
			</thead>
			<tbody>
				{#if paged.length === 0}
					<tr>
						<td colspan={columns.length + (actions ? 1 : 0)} class="text-center text-muted py-4">
							{filterText.trim() ? $_('datatable.no_results') : $_('datatable.empty')}
						</td>
					</tr>
				{:else}
					{#each paged as row}
						<tr>
							{#each columns as col (col.key)}
								<td class={col.class ?? ''}>
									{#if cell}
										{@render cell(row, col.key)}
									{:else}
										{cellText(row, col)}
									{/if}
								</td>
							{/each}
							{#if actions}
								<td class="text-end">{@render actions(row)}</td>
							{/if}
						</tr>
					{/each}
				{/if}
			</tbody>
		</table>
	</div>
{/snippet}

<!-- Tabelle -->
{#if card}
	<div class="card">
		<div class="card-body p-0">
			{@render tableEl()}
		</div>
	</div>
{:else}
	{@render tableEl()}
{/if}

<!-- Paginierung -->
{#if paginated && totalItems > 0}
	<div class="d-flex justify-content-between align-items-center mt-2 flex-wrap gap-2">
		<span class="text-muted small">
			{$_('datatable.showing', { values: { from: showFrom, to: showTo, total: totalItems } })}
		</span>
		<nav aria-label="Seitennavigation">
			<ul class="pagination pagination-sm mb-0">
				<li class="page-item" class:disabled={page === 1}>
					<button class="page-link" onclick={() => (currentPage = 1)} disabled={page === 1}>
						«
					</button>
				</li>
				<li class="page-item" class:disabled={page === 1}>
					<button class="page-link" onclick={() => (currentPage = page - 1)} disabled={page === 1}>
						‹
					</button>
				</li>
				<li class="page-item disabled">
					<span class="page-link">{page} / {totalPages}</span>
				</li>
				<li class="page-item" class:disabled={page === totalPages}>
					<button
						class="page-link"
						onclick={() => (currentPage = page + 1)}
						disabled={page === totalPages}
					>
						›
					</button>
				</li>
				<li class="page-item" class:disabled={page === totalPages}>
					<button
						class="page-link"
						onclick={() => (currentPage = totalPages)}
						disabled={page === totalPages}
					>
						»
					</button>
				</li>
			</ul>
		</nav>
	</div>
{/if}
