<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { page } from '$app/stores';
	import DOMPurify from 'dompurify';
	import { APIError } from '$lib/api/client';
	import { homepageApi, type LigaBerichtDetail } from '$lib/api/homepage';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Container, Spinner, Icon, Button, Card, CardBody } from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';

	const berichtId = $derived(Number($page.params.id));

	let bericht = $state<LigaBerichtDetail | null>(null);
	let loading = $state(true);
	let notFound = $state(false);

	// Nur http/https-Links als externe Links ausgeben (kein javascript:/data:)
	const originalUrl = $derived.by(() => {
		const u = bericht?.source_url?.trim();
		return u && /^https?:\/\//i.test(u) ? u : null;
	});

	// goto() zwischen zwei IDs mountet die Komponente nicht neu — State daher hier komplett
	// zurücksetzen, bevor der neue Bericht geladen wird.
	async function loadData(id: number) {
		loading = true;
		notFound = false;
		bericht = null;
		if (!Number.isInteger(id) || id < 1) {
			notFound = true;
			loading = false;
			return;
		}
		try {
			bericht = await homepageApi.getLigaBericht(id);
		} catch (e) {
			if (e instanceof APIError && e.status === 404) notFound = true;
			else toastFromError(e);
		} finally {
			loading = false;
		}
	}

	$effect(() => {
		loadData(berichtId);
	});

	function formatDatum(d: string): string {
		return new Date(d).toLocaleDateString('de-DE', {
			day: '2-digit',
			month: '2-digit',
			year: 'numeric'
		});
	}
</script>

<svelte:head>
	<title>{bericht?.title ?? $_('berichte.title')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('berichte.startseite'), href: '/' },
			{ label: $_('berichte.title'), href: '/berichte' },
			{ label: bericht?.title ?? '…' }
		]}
	/>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if notFound}
		<div class="text-center py-5">
			<Icon name="journal-text" style="font-size:3rem" class="text-muted mb-3 d-block mx-auto" />
			<h1 class="h4">{$_('berichte.nicht_gefunden_title')}</h1>
			<p class="text-muted">{$_('berichte.nicht_gefunden_text')}</p>
			<Button color="primary" href="/berichte"
				><Icon name="arrow-left" class="me-1" />{$_('berichte.zurueck')}</Button
			>
		</div>
	{:else if bericht}
		<Card class="border-0 shadow-sm">
			<CardBody class="p-4">
				<article>
					<h1 class="h3 mb-1">{bericht.title}</h1>
					<div class="text-muted small mb-3">
						{formatDatum(bericht.published_on)} ·
						<a href="/ligen/{bericht.league_id}?tab=berichte" id="bericht-liga-link"
							>{bericht.league_name}</a
						>
						{#if bericht.author}
							<span id="bericht-autor"
								>· {$_('berichte.von_autor', { values: { autor: bericht.author } })}</span
							>
						{/if}
					</div>
					{#if bericht.image_url}
						<img
							src={bericht.image_url}
							alt={bericht.title}
							class="img-fluid rounded mb-3"
							style="max-width: 300px; max-height: 300px; width: auto; height: auto;"
						/>
					{/if}
					<div class="rich-content">{@html DOMPurify.sanitize(bericht.text)}</div>
					{#if bericht.source || originalUrl}
						<div class="text-muted small mt-4 border-top pt-3" id="bericht-quelle">
							{#if bericht.source}
								<span>{$_('berichte.quelle')}: {bericht.source}</span>
							{/if}
							{#if originalUrl}
								{#if bericht.source}<span class="mx-1">·</span>{/if}
								<a
									href={originalUrl}
									target="_blank"
									rel="noopener noreferrer"
									id="bericht-original"
								>
									{$_('berichte.zum_original')}<Icon name="box-arrow-up-right" class="ms-1" />
								</a>
							{/if}
						</div>
					{/if}
				</article>
			</CardBody>
		</Card>
	{/if}
</Container>
