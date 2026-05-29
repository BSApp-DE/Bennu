<script>
	let { children } = $props();
</script>

<style>
	:global(nav.navbar) {
		display: none !important;
	}
	:global(main) {
		padding: 0 !important;
	}
</style>

{@render children()}
