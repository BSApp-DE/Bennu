<script lang="ts">
	import { _ } from 'svelte-i18n';
	import type { PublicRegion } from '$lib/api/public';
	import { onMount } from 'svelte';
	import RegionTreeNode from './RegionTreeNode.svelte';

	interface RegionNode extends PublicRegion {
		children: RegionNode[];
		totalClubs: number;
	}

	interface Props {
		node: RegionNode;
		selectedId: number | null;
		onSelect: (id: number) => void;
		depth?: number;
	}
	let { node, selectedId, onSelect, depth = 0 }: Props = $props();

	let expanded = $state(false);
	onMount(() => {
		expanded = depth < 1;
	});

	const isSelected = $derived(selectedId === node.id);
	const hasChildren = $derived(node.children.length > 0);
</script>

<li class="region-item">
	<div class="d-flex align-items-center gap-1" style="padding-left: {depth * 16}px">
		{#if hasChildren}
			<button
				id="region-expand-{node.id}"
				type="button"
				class="btn btn-link btn-sm p-0 text-secondary expand-btn"
				onclick={() => (expanded = !expanded)}
				aria-label={expanded ? $_('common.zuklappen') : $_('common.aufklappen')}
				title={expanded ? $_('common.zuklappen') : $_('common.aufklappen')}
			>
				<span class="chevron" class:rotated={expanded}>›</span>
			</button>
		{:else}
			<span style="width: 20px; display: inline-block;"></span>
		{/if}

		<button
			type="button"
			class="btn btn-link btn-sm text-start region-name px-1 py-0"
			class:active={isSelected}
			onclick={() => onSelect(node.id)}
		>
			{node.name}
			{#if node.totalClubs > 0}
				<span
					class="badge rounded-pill ms-1"
					class:bg-primary={isSelected}
					class:bg-secondary={!isSelected}
					class:text-white={true}>{node.totalClubs}</span
				>
			{/if}
		</button>
	</div>

	{#if hasChildren && expanded}
		<ul class="list-unstyled mb-0">
			{#each node.children as child (child.id)}
				<RegionTreeNode node={child} {selectedId} {onSelect} depth={depth + 1} />
			{/each}
		</ul>
	{/if}
</li>

<style>
	.region-item {
		line-height: 1.4;
	}
	.expand-btn {
		font-size: 1rem;
		line-height: 1;
		width: 20px;
		text-decoration: none !important;
	}
	.chevron {
		display: inline-block;
		transition: transform 0.15s;
		font-size: 1.1rem;
	}
	.chevron.rotated {
		transform: rotate(90deg);
	}
	.region-name {
		text-decoration: none !important;
		color: inherit;
		font-size: 0.875rem;
	}
	.region-name.active {
		color: var(--bs-primary);
		font-weight: 600;
	}
	.region-name:hover {
		color: var(--bs-primary);
	}
	:global([data-bs-theme='dark']) .region-name.active,
	:global([data-bs-theme='dark']) .region-name:hover {
		color: var(--bs-primary-text-emphasis);
	}
</style>
