<script lang="ts">
	import { Container } from '@sveltestrap/sveltestrap';
	import DocArticle from '$lib/components/DocArticle.svelte';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();
</script>

<Container class="py-4">
	<DocArticle slug={data.slug} />
</Container>
