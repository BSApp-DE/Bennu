<script lang="ts">
	import DocArticle from '$lib/components/DocArticle.svelte';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();
</script>

<DocArticle slug={data.slug} dir="workflows" />
