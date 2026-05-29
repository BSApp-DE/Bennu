<script lang="ts">
	import AuthCard from '$lib/components/AuthCard.svelte';
	let { title = 'Test' }: { title?: string } = $props();
</script>

<AuthCard {title}>
	{#snippet children()}
		<p data-testid="card-content">Inhalt</p>
	{/snippet}
</AuthCard>
