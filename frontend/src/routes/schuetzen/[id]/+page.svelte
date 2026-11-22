<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { publicApi, type PublicSchuetzeDetail } from '$lib/api/public';
	import { APIError } from '$lib/api/client';
	import { Container, Spinner, Icon, Modal, ModalBody } from '@sveltestrap/sveltestrap';
	import DOMPurify from 'dompurify';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import ShooterHitDistribution from '$lib/components/ShooterHitDistribution.svelte';
	import ShooterConsistency from '$lib/components/ShooterConsistency.svelte';
	import ShooterFormCurve from '$lib/components/ShooterFormCurve.svelte';
	import ShooterPersonalBests from '$lib/components/ShooterPersonalBests.svelte';
	import ShooterSetProgression from '$lib/components/ShooterSetProgression.svelte';

	const schuetzeId = $derived(Number($page.params.id));

	let schuetze = $state<PublicSchuetzeDetail | null>(null);
	let notFound = $state(false);
	let loading = $state(true);
	let lightboxOpen = $state(false);
	// Gemeinsame Saison-Auswahl für alle Statistik-Komponenten ('all' = alle Saisons)
	let selectedSeason = $state<string>('all');
	// Aktiver Statistik-Tab (nur der aktive Tab rendert und lädt seine Daten)
	type StatTab = 'treffer' | 'konstanz' | 'formkurve' | 'satz' | 'best';
	let activeTab = $state<StatTab>('treffer');
	const STAT_TABS: { key: StatTab; icon: string; label: string }[] = [
		{ key: 'treffer', icon: 'bullseye', label: 'schuetze.trefferverteilung' },
		{ key: 'konstanz', icon: 'distribute-vertical', label: 'schuetze.konstanz' },
		{ key: 'formkurve', icon: 'graph-up-arrow', label: 'schuetze.formkurve' },
		{ key: 'satz', icon: 'list-ol', label: 'schuetze.satzverlauf' },
		{ key: 'best', icon: 'trophy', label: 'schuetze.bestleistungen' }
	];

	const seasonOptions = $derived.by(() => {
		const seen = new Set<number>();
		return (schuetze?.statistics ?? []).filter((s) => {
			if (seen.has(s.event_id)) return false;
			seen.add(s.event_id);
			return true;
		});
	});
	const selectedEventId = $derived(selectedSeason === 'all' ? null : Number(selectedSeason));

	onMount(async () => {
		loading = true;
		try {
			schuetze = await publicApi.getSchuetze(schuetzeId);
			// Default: jüngste Saison (Backend liefert absteigend nach Sportjahr)
			if (schuetze.statistics.length > 0) selectedSeason = String(schuetze.statistics[0].event_id);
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
		{schuetze ? `${schuetze.first_name} ${schuetze.last_name}` : $_('schuetze.loading')} – BSApp - Bennu
	</title>
</svelte:head>

<Container xl class="py-4">
	<!-- Breadcrumb -->
	<nav aria-label="breadcrumb" class="mb-3">
		<ol class="breadcrumb">
			<li class="breadcrumb-item">
				{#if schuetze}
					<a href="/vereine/{schuetze.club.id}">{schuetze.club.name}</a>
				{:else}
					<span>…</span>
				{/if}
			</li>
			<li class="breadcrumb-item active">
				{schuetze ? `${schuetze.first_name} ${schuetze.last_name}` : '…'}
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
			{#if schuetze.photo_url}
				<button
					id="foto-lightbox-open"
					type="button"
					class="border-0 p-0 bg-transparent flex-shrink-0"
					onclick={() => (lightboxOpen = true)}
					style="cursor:zoom-in"
					aria-label={$_('schuetze.foto_vergroessern')}
					title={$_('schuetze.foto_vergroessern')}
				>
					<img
						src={schuetze.photo_url}
						alt="{schuetze.first_name} {schuetze.last_name}"
						class="rounded-circle"
						style="width:120px;height:120px;object-fit:cover;"
					/>
				</button>
			{:else}
				<Icon name="person-circle" class="text-secondary flex-shrink-0" style="font-size:7rem;" />
			{/if}
			<div>
				<h1 class="mb-1">{schuetze.first_name} {schuetze.last_name}</h1>
				<p class="text-muted mb-0">
					<Icon name="building" class="me-1" />
					<a href="/vereine/{schuetze.club.id}" class="text-decoration-none text-muted">
						{schuetze.club.name}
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
				{#if schuetze.statistics.length === 0}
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
							{#each schuetze.statistics as s (s.event_id)}
								<tr>
									<td>{s.season}</td>
									<td>{s.league_name}</td>
									<td class="text-end fw-semibold"
										>{s.average !== null ? s.average.toFixed(2) : '–'}</td
									>
								</tr>
							{/each}
						</tbody>
					</table>
				{/if}
			</div>
		</div>

		<!-- Statistiken mit Saison-Auswahl -->
		<div class="card shadow-sm border-0 mt-4">
			<div
				class="card-header bg-transparent fw-semibold d-flex flex-wrap align-items-center justify-content-between gap-2"
			>
				<span><Icon name="graph-up" class="me-1" />{$_('schuetze.statistiken_bereich')}</span>
				<div class="d-flex align-items-center gap-2">
					<label for="season-select" class="form-label mb-0 fw-normal"
						>{$_('schuetze.saison_label')}</label
					>
					<select
						id="season-select"
						class="form-select form-select-sm w-auto"
						bind:value={selectedSeason}
					>
						<option value="all">{$_('schuetze.saison_alle')}</option>
						{#each seasonOptions as s (s.event_id)}
							<option value={String(s.event_id)}>{s.season} – {s.league_name}</option>
						{/each}
					</select>
				</div>
			</div>
			<div class="card-body">
				<ul class="nav nav-tabs tab-scroll mb-3">
					{#each STAT_TABS as t (t.key)}
						<li class="nav-item">
							<button
								type="button"
								class="nav-link"
								class:active={activeTab === t.key}
								onclick={() => (activeTab = t.key)}
							>
								<Icon name={t.icon} class="me-1" />{$_(t.label)}
							</button>
						</li>
					{/each}
				</ul>
				{#if activeTab === 'treffer'}
					<ShooterHitDistribution memberId={schuetze.id} eventId={selectedEventId} />
				{:else if activeTab === 'konstanz'}
					<ShooterConsistency memberId={schuetze.id} eventId={selectedEventId} />
				{:else if activeTab === 'formkurve'}
					<ShooterFormCurve memberId={schuetze.id} eventId={selectedEventId} />
				{:else if activeTab === 'satz'}
					<ShooterSetProgression memberId={schuetze.id} eventId={selectedEventId} />
				{:else}
					<ShooterPersonalBests memberId={schuetze.id} eventId={selectedEventId} />
				{/if}
			</div>
		</div>
	{/if}
</Container>

{#if schuetze?.photo_url}
	<Modal isOpen={lightboxOpen} toggle={() => (lightboxOpen = false)} size="lg" centered>
		<ModalBody class="p-0 text-center bg-dark rounded">
			<button
				id="foto-lightbox-close"
				type="button"
				class="border-0 p-0 bg-transparent w-100"
				onclick={() => (lightboxOpen = false)}
				style="cursor:zoom-out"
				aria-label={$_('common.close')}
				title={$_('common.close')}
			>
				<img
					src={schuetze.photo_url}
					alt="{schuetze.first_name} {schuetze.last_name}"
					class="img-fluid rounded"
					style="max-height:90vh;"
				/>
			</button>
		</ModalBody>
	</Modal>
{/if}

<style>
	/* Horizontal scrollbare Tab-Leiste — kein Umbruch auf Mobile (wie Liga-Hub) */
	.tab-scroll {
		flex-wrap: nowrap;
		overflow-x: auto;
		-webkit-overflow-scrolling: touch;
		scrollbar-width: none;
	}
	.tab-scroll::-webkit-scrollbar {
		display: none;
	}
	.tab-scroll :global(.nav-link) {
		white-space: nowrap;
	}
</style>
