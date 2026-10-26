<script lang="ts">
	import Layout from '../../routes/verwaltung/+layout.svelte';
</script>

<Layout>
	{#snippet children()}
		<div data-testid="verwaltung-inhalt">Inhalt</div>
	{/snippet}
</Layout>
