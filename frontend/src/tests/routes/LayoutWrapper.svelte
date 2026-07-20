<script lang="ts">
	import Layout from '../../routes/+layout.svelte';
</script>

<Layout>
	{#snippet children()}
		<div data-testid="page-content">Inhalt</div>
	{/snippet}
</Layout>
