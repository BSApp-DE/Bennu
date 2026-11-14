<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { homepageApi, type LigaBerichtListItem } from '$lib/api/homepage';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Spinner, Icon, Card, CardBody } from '@sveltestrap/sveltestrap';
	import LigaBerichtListItemView from '$lib/components/homepage/LigaBerichtListItem.svelte';

	interface Props {
		ligaId: number;
	}
	let { ligaId }: Props = $props();

	let berichte = $state<LigaBerichtListItem[]>([]);
	let loading = $state(true);

	onMount(async () => {
		try {
			berichte = await homepageApi.getAlleLigaBerichte(ligaId);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});
</script>

{#if loading}
	<div class="text-center py-5"><Spinner /></div>
{:else if berichte.length === 0}
	<p class="text-muted text-center py-4">
		<Icon name="journal-text" class="me-1" />{$_('berichte.leer_liga')}
	</p>
{:else}
	<Card class="border-0 shadow-sm">
		<CardBody class="p-0">
			<ul class="list-group list-group-flush">
				{#each berichte as bericht (bericht.id)}
					<li class="list-group-item py-3">
						<LigaBerichtListItemView {bericht} zeigeLiga={false} />
					</li>
				{/each}
			</ul>
		</CardBody>
	</Card>
{/if}
