<script lang="ts">
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import LigaDetail from '$lib/components/LigaDetail.svelte';

	const ligaId = $derived(Number($page.params.liga_id));
	const activeTab = $derived($page.url.searchParams.get('tab') ?? 'uebersicht');

	function setTab(tab: string) {
		goto(`?tab=${tab}`, { replaceState: true, noScroll: true, keepFocus: true });
	}
</script>

<LigaDetail {ligaId} tab={activeTab} onTabChange={setTab} />
