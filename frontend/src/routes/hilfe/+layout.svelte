<script lang="ts">
	import { Container } from '@sveltestrap/sveltestrap';
	import HilfeSidebar from '$lib/components/HilfeSidebar.svelte';

	let { children } = $props();
</script>

<Container class="py-4">
	<div class="row g-4">
		<div class="col-md-3">
			<HilfeSidebar />
		</div>
		<div class="col-md-9">
			{@render children()}
		</div>
	</div>
</Container>
