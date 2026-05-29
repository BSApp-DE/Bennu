<script lang="ts">
	import PermGuard from '$lib/components/PermGuard.svelte';

	let { permission = '', group = '' }: { permission?: string; group?: string } = $props();
</script>

<PermGuard {permission} {group}>
	{#snippet children()}
		<span data-testid="allowed-content">Erlaubt</span>
	{/snippet}
	{#snippet fallback()}
		<span data-testid="fallback-content">Nicht erlaubt</span>
	{/snippet}
</PermGuard>
