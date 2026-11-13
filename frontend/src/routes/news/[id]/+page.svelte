<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { page } from '$app/stores';
	import DOMPurify from 'dompurify';
	import { APIError } from '$lib/api/client';
	import { homepageApi, type NewsBeitragDetail } from '$lib/api/homepage';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Container, Spinner, Icon, Button, Card, CardBody } from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';

	const beitragId = $derived(Number($page.params.id));

	let beitrag = $state<NewsBeitragDetail | null>(null);
	let loading = $state(true);
	let notFound = $state(false);

	// goto() zwischen zwei IDs mountet die Komponente nicht neu — State daher hier komplett
	// zurücksetzen, bevor der neue Beitrag geladen wird.
	async function loadData(id: number) {
		loading = true;
		notFound = false;
		beitrag = null;
		if (!Number.isInteger(id) || id < 1) {
			notFound = true;
			loading = false;
			return;
		}
		try {
			beitrag = await homepageApi.getNewsBeitrag(id);
		} catch (e) {
			if (e instanceof APIError && e.status === 404) notFound = true;
			else toastFromError(e);
		} finally {
			loading = false;
		}
	}

	$effect(() => {
		loadData(beitragId);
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
	<title>{beitrag?.titel ?? $_('news.title')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('news.startseite'), href: '/' },
			{ label: $_('news.title'), href: '/news' },
			{ label: beitrag?.titel ?? '…' }
		]}
	/>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if notFound}
		<div class="text-center py-5">
			<Icon name="newspaper" style="font-size:3rem" class="text-muted mb-3 d-block mx-auto" />
			<h1 class="h4">{$_('news.nicht_gefunden_title')}</h1>
			<p class="text-muted">{$_('news.nicht_gefunden_text')}</p>
			<Button color="primary" href="/news"
				><Icon name="arrow-left" class="me-1" />{$_('news.zurueck')}</Button
			>
		</div>
	{:else if beitrag}
		<Card class="border-0 shadow-sm">
			<CardBody class="p-4">
				<article>
					<h1 class="h3 mb-1">{beitrag.titel}</h1>
					<div class="text-muted small mb-3">{formatDatum(beitrag.veroeffentlicht_am)}</div>
					{#if beitrag.bild_url}
						<img
							src={beitrag.bild_url}
							alt={beitrag.titel}
							class="img-fluid rounded mb-3"
							style="max-width: 300px; max-height: 300px; width: auto; height: auto;"
						/>
					{/if}
					<div class="rich-content">{@html DOMPurify.sanitize(beitrag.text)}</div>
				</article>
			</CardBody>
		</Card>
	{/if}
</Container>
