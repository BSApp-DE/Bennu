<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Icon } from '@sveltestrap/sveltestrap';
	import type { TreeRow } from '$lib/ligen/tree';

	interface Props {
		rows: TreeRow[];
		selectedId: number | null;
		/** Suchtreffer: flache Liste mit Regions-Badge. */
		showRegion?: boolean;
		onToggle: (id: number) => void;
		onActivate: (row: TreeRow) => void;
	}

	let { rows, selectedId, showRegion = false, onToggle, onActivate }: Props = $props();

	const MAX_INDENT = 6;

	let tree = $state<HTMLElement | null>(null);

	function mains(): HTMLElement[] {
		return tree ? [...tree.querySelectorAll<HTMLElement>('[data-tree-main]')] : [];
	}

	function onKeydown(event: KeyboardEvent, row: TreeRow) {
		const list = mains();
		const idx = list.indexOf(event.currentTarget as HTMLElement);
		if (event.key === 'ArrowDown') {
			event.preventDefault();
			list[idx + 1]?.focus();
		} else if (event.key === 'ArrowUp') {
			event.preventDefault();
			list[idx - 1]?.focus();
		} else if (event.key === 'ArrowRight' && row.hasChildren && !row.expanded) {
			event.preventDefault();
			onToggle(row.liga.id);
		} else if (event.key === 'ArrowLeft' && row.hasChildren && row.expanded) {
			event.preventDefault();
			onToggle(row.liga.id);
		}
	}
</script>

<ul
	class="list-group list-group-flush ligen-tree"
	role="tree"
	aria-label={$_('ligen_uebersicht.tree_aria')}
	bind:this={tree}
>
	{#each rows as row (row.liga.id)}
		{@const liga = row.liga}
		<li
			class="list-group-item d-flex align-items-center gap-1 py-1 pe-2 tree-row"
			class:selected={selectedId === liga.id}
			role="treeitem"
			aria-level={row.depth + 1}
			aria-selected={selectedId === liga.id}
			aria-expanded={row.hasChildren ? row.expanded : undefined}
			style="padding-left: {Math.min(row.depth, MAX_INDENT) * 1 + 0.25}rem"
		>
			{#if row.hasChildren}
				<button
					type="button"
					class="btn btn-sm btn-link text-body p-1 chevron"
					aria-label={row.expanded
						? $_('ligen_uebersicht.collapse')
						: $_('ligen_uebersicht.expand')}
					onclick={() => onToggle(liga.id)}
				>
					<Icon name={row.expanded ? 'chevron-down' : 'chevron-right'} />
				</button>
			{:else}
				<span class="chevron-spacer"></span>
			{/if}

			<button
				type="button"
				class="btn btn-link text-body text-decoration-none text-start d-flex align-items-center gap-2 flex-grow-1 min-w-0 p-1"
				class:fw-semibold={row.depth === 0}
				title={liga.name}
				data-tree-main
				onclick={() => onActivate(row)}
				onkeydown={(e) => onKeydown(e, row)}
			>
				{#if liga.logo_url}
					<img src={liga.logo_url} alt="" class="tree-logo logo-surface" />
				{:else}
					<span class="tree-logo-placeholder text-secondary"><Icon name="trophy" /></span>
				{/if}
				<span class="text-truncate">{liga.name}</span>
				{#if showRegion}
					<span
						class="badge bg-secondary-subtle text-secondary-emphasis small ms-auto flex-shrink-0"
					>
						{liga.region_name}
					</span>
				{/if}
			</button>

			<!-- eslint-disable svelte/no-navigation-without-resolve -->
			<a
				href="/ligen/{liga.id}?tab=tabelle"
				class="btn btn-sm btn-link text-nowrap flex-shrink-0 tabelle-link"
				aria-label="{$_('ligen_uebersicht.zur_tabelle')}: {liga.name}"
			>
				{$_('ligen_uebersicht.zur_tabelle')}<Icon name="chevron-right" class="ms-1" />
			</a>
			<!-- eslint-enable svelte/no-navigation-without-resolve -->
		</li>
	{/each}
</ul>

<style>
	.tree-row.selected {
		background: var(--bs-primary-bg-subtle);
		box-shadow: inset 3px 0 0 var(--bs-primary);
	}
	.chevron,
	.chevron-spacer {
		width: 1.75rem;
		flex-shrink: 0;
		text-align: center;
	}
	.tree-logo,
	.tree-logo-placeholder {
		width: 28px;
		height: 28px;
		object-fit: contain;
		flex-shrink: 0;
		display: inline-flex;
		align-items: center;
		justify-content: center;
	}
	.min-w-0 {
		min-width: 0;
	}
</style>
