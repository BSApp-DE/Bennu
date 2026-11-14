<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Badge } from '@sveltestrap/sveltestrap';
	import logo from '$lib/assets/BL-Logo-Right-Color.svg';
	import type { LigaBerichtListItem } from '$lib/api/homepage';

	interface Props {
		bericht: LigaBerichtListItem;
		/** Liga-Badge anzeigen (im Liga-Reiter überflüssig) */
		zeigeLiga?: boolean;
	}
	let { bericht, zeigeLiga = true }: Props = $props();

	function formatDatum(d: string): string {
		return new Date(d).toLocaleDateString('de-DE', {
			day: '2-digit',
			month: '2-digit',
			year: 'numeric'
		});
	}
</script>

<div class="d-flex gap-3 align-items-start">
	<a href="/berichte/{bericht.id}" class="flex-shrink-0" tabindex="-1" aria-hidden="true">
		{#if bericht.bild_url}
			<img src={bericht.bild_url} alt={bericht.titel} class="bericht-thumb rounded" />
		{:else}
			<img
				src={logo}
				alt={$_('berichte.bild_platzhalter')}
				class="bericht-thumb bericht-thumb-logo rounded p-2 bg-light"
			/>
		{/if}
	</a>
	<div class="min-w-0">
		<h3 class="h6 mb-1">
			<a href="/berichte/{bericht.id}" class="text-decoration-none fw-semibold">{bericht.titel}</a>
		</h3>
		<div class="text-muted small mb-1">
			{formatDatum(bericht.veroeffentlicht_am)}
			{#if zeigeLiga}
				<Badge color="primary" class="ms-1">{bericht.liga_name}</Badge>
			{/if}
			{#if bericht.quelle}
				<span class="ms-1">· {$_('berichte.quelle')}: {bericht.quelle}</span>
			{/if}
		</div>
		<p class="mb-0">{bericht.auszug}</p>
	</div>
</div>

<style>
	.bericht-thumb {
		width: 96px;
		height: 96px;
		object-fit: cover;
	}
	.bericht-thumb-logo {
		object-fit: contain;
	}
</style>
