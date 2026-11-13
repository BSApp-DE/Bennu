<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { publicApi, type PublicMannschaftDetail } from '$lib/api/public';
	import { Container, Spinner, Icon, Badge, Modal, ModalBody } from '@sveltestrap/sveltestrap';
	import DOMPurify from 'dompurify';

	let lightboxOpen = $state(false);
	import { toastFromError } from '$lib/stores/toast.svelte';

	const mannschaftId = $derived(Number($page.params.id));

	let mannschaft = $state<PublicMannschaftDetail | null>(null);
	let loading = $state(true);
	let notFound = $state(false);

	onMount(async () => {
		loading = true;
		try {
			mannschaft = await publicApi.getMannschaftDetail(mannschaftId);
		} catch (e: unknown) {
			const status = (e as { status?: number })?.status;
			if (status === 404) {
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
	<title>{mannschaft?.name ?? $_('mannschaft.loading')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<!-- Breadcrumb -->
	<nav aria-label="breadcrumb" class="mb-3">
		<ol class="breadcrumb">
			{#if mannschaft}
				<li class="breadcrumb-item">
					<a href="/vereine/{mannschaft.verein.id}">{mannschaft.verein.name}</a>
				</li>
			{/if}
			<li class="breadcrumb-item active">{mannschaft?.name ?? '…'}</li>
		</ol>
	</nav>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if notFound}
		<div class="text-center py-5">
			<Icon name="exclamation-triangle" class="text-warning mb-3" style="font-size:3rem" />
			<p class="text-muted">{$_('mannschaft.not_found')}</p>
		</div>
	{:else if mannschaft}
		<!-- Header -->
		<div class="d-flex align-items-start justify-content-between flex-wrap gap-3 mb-4">
			<div>
				<h1 class="mb-1">
					<Badge color="primary" class="me-2 fs-5">{mannschaft.nummer}</Badge>
					{mannschaft.verein.name}
				</h1>
				<p class="text-muted mb-0">
					<a href="/vereine/{mannschaft.verein.id}" class="text-decoration-none text-muted">
						<Icon name="geo-alt" class="me-1" />{mannschaft.verein.name}
					</a>
				</p>
				{#if mannschaft.veranstaltung}
					<p class="text-muted mb-0 small mt-1">
						<Icon name="trophy" class="me-1" />{mannschaft.veranstaltung.liga_name}
						&nbsp;·&nbsp;{mannschaft.veranstaltung.saison}
					</p>
				{:else}
					<p class="text-muted mb-0 small mt-1">{$_('mannschaft.kein_kontext')}</p>
				{/if}
			</div>
			{#if mannschaft.foto_url}
				<button
					type="button"
					class="border-0 p-0 bg-transparent"
					onclick={() => (lightboxOpen = true)}
					title="Vergrößern"
					style="cursor:zoom-in"
				>
					<img
						src={mannschaft.foto_url}
						alt={mannschaft.name}
						class="rounded"
						style="max-height:200px;max-width:300px;object-fit:cover;"
					/>
				</button>
			{/if}
		</div>

		<!-- Beschreibung -->
		{#if mannschaft.beschreibung}
			<div class="card mb-4">
				<div class="card-body">
					<div class="rich-content mb-0">{@html DOMPurify.sanitize(mannschaft.beschreibung)}</div>
				</div>
			</div>
		{/if}

		<!-- Kader -->
		<div class="card">
			<div class="card-header fw-semibold">
				<Icon name="person-lines-fill" class="me-1" />{$_('mannschaft.kader')}
				<span class="text-muted fw-normal ms-2 small">({mannschaft.mitglieder.length})</span>
			</div>
			<div class="card-body p-0">
				{#if mannschaft.mitglieder.length === 0}
					<p class="text-muted m-3">{$_('mannschaft.kein_kader')}</p>
				{:else}
					<table class="table table-striped table-hover mb-0">
						<thead>
							<tr>
								<th style="width:70px">{$_('mannschaft.rueckennummer')}</th>
								<th>{$_('mannschaft.name')}</th>
							</tr>
						</thead>
						<tbody>
							{#each mannschaft.mitglieder as m (m.id)}
								<tr>
									<td class="fw-semibold">{m.rueckennummer ?? '—'}</td>
									<td>
										<a href="/schuetzen/{m.id}">{m.vorname} {m.nachname}</a>
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				{/if}
			</div>
		</div>
	{/if}
</Container>

{#if mannschaft?.foto_url}
	<Modal isOpen={lightboxOpen} toggle={() => (lightboxOpen = false)} size="xl" centered>
		<ModalBody class="p-0 text-center bg-dark rounded">
			<button
				type="button"
				class="border-0 p-0 bg-transparent w-100"
				onclick={() => (lightboxOpen = false)}
				style="cursor:zoom-out"
			>
				<img
					src={mannschaft.foto_url}
					alt={mannschaft.name}
					class="img-fluid rounded"
					style="max-height:90vh;"
				/>
			</button>
		</ModalBody>
	</Modal>
{/if}
