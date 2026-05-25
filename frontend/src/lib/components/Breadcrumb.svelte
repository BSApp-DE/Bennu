<script lang="ts">
	export interface Crumb {
		label: string;
		href?: string;
	}

	let { items }: { items: Crumb[] } = $props();
</script>

<nav aria-label="breadcrumb" class="mb-3">
	<ol class="breadcrumb mb-0">
		{#each items as item, i (i)}
			{#if i === items.length - 1}
				<li class="breadcrumb-item active" aria-current="page">{item.label}</li>
			{:else}
				<li class="breadcrumb-item">
					<a href={item.href} class="text-decoration-none">{item.label}</a>
				</li>
			{/if}
		{/each}
	</ol>
</nav>
