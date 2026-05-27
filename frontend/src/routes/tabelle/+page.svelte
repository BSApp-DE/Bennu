<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { Container, Spinner } from '@sveltestrap/sveltestrap';

	const LS_LIGA = 'tabelle_liga_id';

	onMount(() => {
		const storedLiga = localStorage.getItem(LS_LIGA);
		if (storedLiga) {
			goto(`/ligen/${storedLiga}?tab=tabelle`, { replaceState: true });
		} else {
			goto('/ligen', { replaceState: true });
		}
	});
</script>

<Container class="text-center py-5">
	<Spinner />
</Container>
