<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { publicApi, type PublicSchuetzeDetail } from '$lib/api/public';
	import { APIError } from '$lib/api/client';
	import { Container, Spinner, Icon, Modal, ModalBody, Tooltip } from '@sveltestrap/sveltestrap';
	import DOMPurify from 'dompurify';
	import { toastFromError } from '$lib/stores/toast.svelte';

	const schuetzeId = $derived(Number($page.params.id));

	let schuetze = $state<PublicSchuetzeDetail | null>(null);
	let notFound = $state(false);
	let loading = $state(true);
	let lightboxOpen = $state(false);

	onMount(async () => {
		loading = true;
		try {
			schuetze = await publicApi.getSchuetze(schuetzeId);
		} catch (e) {
			if (e instanceof APIError && e.status === 404) {
				notFound = true;
			} else {
				toastFromError(e);
			}
		} finally {
			loading = false;
		}
	});
</script>

<svelte:head>
	<title>
		{schuetze ? `${schuetze.vorname} ${schuetze.nachname}` : $_('schuetze.loading')} – BSApp-Liga
	</title>
</svelte:head>

<Container xl class="py-4">
	<!-- Breadcrumb -->
	<nav aria-label="breadcrumb" class="mb-3">
		<ol class="breadcrumb">
			<li class="breadcrumb-item">
				{#if schuetze}
					<a href="/vereine/{schuetze.verein.id}">{schuetze.verein.name}</a>
				{:else}
					<span>…</span>
				{/if}
			</li>
			<li class="breadcrumb-item active">
				{schuetze ? `${schuetze.vorname} ${schuetze.nachname}` : '…'}
			</li>
		</ol>
	</nav>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if notFound}
		<p class="text-muted text-center py-5">{$_('schuetze.not_found')}</p>
	{:else if schuetze}
		<!-- Header -->
		<div class="d-flex align-items-center gap-4 mb-4 flex-wrap">
			{#if schuetze.foto_url}
				<button
					id="foto-lightbox-open"
					type="button"
					class="border-0 p-0 bg-transparent flex-shrink-0"
					onclick={() => (lightboxOpen = true)}
					style="cursor:zoom-in"
					aria-label={$_('schuetze.foto_vergroessern')}
				>
					<img
						src={schuetze.foto_url}
						alt="{schuetze.vorname} {schuetze.nachname}"
						class="rounded-circle"
						style="width:120px;height:120px;object-fit:cover;"
					/>
				</button>
				<Tooltip target="foto-lightbox-open" delay={500}>{$_('schuetze.foto_vergroessern')}</Tooltip
				>
			{:else}
				<Icon name="person-circle" class="text-secondary flex-shrink-0" style="font-size:7rem;" />
			{/if}
			<div>
				<h1 class="mb-1">{schuetze.vorname} {schuetze.nachname}</h1>
				<p class="text-muted mb-0">
					<Icon name="building" class="me-1" />
					<a href="/vereine/{schuetze.verein.id}" class="text-decoration-none text-muted">
						{schuetze.verein.name}
					</a>
				</p>
			</div>
		</div>

		<!-- Bio -->
		{#if schuetze.bio}
			<div class="card mb-4 shadow-sm border-0">
				<div class="card-body rich-content">{@html DOMPurify.sanitize(schuetze.bio)}</div>
			</div>
		{/if}

		<!-- Statistik-Tabelle -->
		<div class="card shadow-sm border-0">
			<div class="card-header bg-transparent fw-semibold">
				<Icon name="bar-chart-line" class="me-1" />{$_('schuetze.statistiken')}
			</div>
			<div class="card-body p-0">
				{#if schuetze.statistiken.length === 0}
					<p class="text-muted m-3">{$_('schuetze.keine_statistiken')}</p>
				{:else}
					<table class="table table-striped table-hover mb-0">
						<thead class="table-light">
							<tr>
								<th>{$_('schuetze.col_saison')}</th>
								<th>{$_('schuetze.col_liga')}</th>
								<th class="text-end">{$_('schuetze.col_schnitt')}</th>
							</tr>
						</thead>
						<tbody>
							{#each schuetze.statistiken as s (s.veranstaltung_id)}
								<tr>
									<td>{s.saison}</td>
									<td>{s.liga_name}</td>
									<td class="text-end fw-semibold"
										>{s.schnitt !== null ? s.schnitt.toFixed(2) : '–'}</td
									>
								</tr>
							{/each}
						</tbody>
					</table>
				{/if}
			</div>
		</div>
	{/if}
</Container>

{#if schuetze?.foto_url}
	<Modal isOpen={lightboxOpen} toggle={() => (lightboxOpen = false)} size="lg" centered>
		<ModalBody class="p-0 text-center bg-dark rounded">
			<button
				id="foto-lightbox-close"
				type="button"
				class="border-0 p-0 bg-transparent w-100"
				onclick={() => (lightboxOpen = false)}
				style="cursor:zoom-out"
				aria-label={$_('common.close')}
			>
				<img
					src={schuetze.foto_url}
					alt="{schuetze.vorname} {schuetze.nachname}"
					class="img-fluid rounded"
					style="max-height:90vh;"
				/>
			</button>
			<Tooltip target="foto-lightbox-close" delay={500}>{$_('common.close')}</Tooltip>
		</ModalBody>
	</Modal>
{/if}
