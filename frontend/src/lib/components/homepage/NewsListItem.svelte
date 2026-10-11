<script lang="ts">
	import { _ } from 'svelte-i18n';
	import logo from '$lib/assets/BL-Logo-Right-Color.svg';
	import type { NewsBeitragListItem } from '$lib/api/homepage';

	interface Props {
		beitrag: NewsBeitragListItem;
	}
	let { beitrag }: Props = $props();

	function formatDatum(d: string): string {
		return new Date(d).toLocaleDateString('de-DE', {
			day: '2-digit',
			month: '2-digit',
			year: 'numeric'
		});
	}
</script>

<div class="d-flex gap-3 align-items-start">
	<a href="/news/{beitrag.id}" class="flex-shrink-0" tabindex="-1" aria-hidden="true">
		{#if beitrag.bild_url}
			<img src={beitrag.bild_url} alt={beitrag.titel} class="news-thumb rounded" />
		{:else}
			<img
				src={logo}
				alt={$_('news.bild_platzhalter')}
				class="news-thumb news-thumb-logo rounded p-2 bg-light"
			/>
		{/if}
	</a>
	<div class="min-w-0">
		<h3 class="h6 mb-1">
			<a href="/news/{beitrag.id}" class="text-decoration-none fw-semibold">{beitrag.titel}</a>
		</h3>
		<div class="text-muted small mb-1">{formatDatum(beitrag.veroeffentlicht_am)}</div>
		<p class="mb-0">{beitrag.auszug}</p>
	</div>
</div>

<style>
	.news-thumb {
		width: 96px;
		height: 96px;
		object-fit: cover;
	}
	.news-thumb-logo {
		object-fit: contain;
	}
</style>
