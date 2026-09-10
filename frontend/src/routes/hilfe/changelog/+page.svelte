<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { Alert, Container } from '@sveltestrap/sveltestrap';
	import DocArticle from '$lib/components/DocArticle.svelte';
	import { publicApi, type PublicVersion } from '$lib/api/public';
	import { toastFromError } from '$lib/stores/toast.svelte';

	// Läuft die Version-Abfrage schief (z.B. Netzwerk), soll das den Changelog-Artikel
	// selbst nicht blockieren — Banner bleibt dann einfach weg (Issue #54).
	let version = $state<PublicVersion | null>(null);

	onMount(async () => {
		try {
			version = await publicApi.getVersion();
		} catch (e) {
			toastFromError(e);
		}
	});
</script>

<Container class="py-4 changelog-seite">
	{#if version}
		<Alert color="info" class="d-inline-block">
			{$_('hilfe.changelog.aktuelle_version', {
				values: { version: version.version, datum: version.build_date ?? '–' }
			})}
		</Alert>
	{/if}

	<DocArticle dir="changelog" headingTag="h1" />
</Container>

<style>
	:global(.changelog-seite article h2) {
		display: inline-block;
		background-color: var(--bs-secondary-bg, #e9ecef);
		border-radius: 0.375rem;
		padding: 0.15em 0.6em;
		font-size: 1.1rem;
	}
</style>
