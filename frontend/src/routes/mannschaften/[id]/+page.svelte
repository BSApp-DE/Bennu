<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { publicApi, type PublicMannschaftDetail } from '$lib/api/public';
	import { Container, Spinner, Icon, Badge, Modal, ModalBody } from '@sveltestrap/sveltestrap';
	import DOMPurify from 'dompurify';
	import TeamRecord from '$lib/components/TeamRecord.svelte';
	import TeamComparison from '$lib/components/TeamComparison.svelte';
	import TeamResultProfile from '$lib/components/TeamResultProfile.svelte';
	import TeamStandingsHistory from '$lib/components/TeamStandingsHistory.svelte';
	import TeamCloseResults from '$lib/components/TeamCloseResults.svelte';
	import TeamComeback from '$lib/components/TeamComeback.svelte';

	let lightboxOpen = $state(false);
	import { toastFromError } from '$lib/stores/toast.svelte';

	const mannschaftId = $derived(Number($page.params.id));

	let mannschaft = $state<PublicMannschaftDetail | null>(null);
	let loading = $state(true);
	let notFound = $state(false);

	// Statistik-Reiter (wie Liga-Hub/Schützenseite) — weitere Auswertungen kommen hier hinzu
	type StatTab = 'bilanz' | 'vergleich' | 'profil' | 'verlauf' | 'knapp' | 'comeback';
	// Deep-Link `?gegner=<id>`: Gegner vorwählen und direkt den Vergleich zeigen
	const gegnerParam = Number($page.url.searchParams.get('gegner'));
	const initialOpponentId = Number.isInteger(gegnerParam) && gegnerParam > 0 ? gegnerParam : null;
	let activeTab = $state<StatTab>(initialOpponentId ? 'vergleich' : 'bilanz');
	const STAT_TABS: { key: StatTab; icon: string; label: string }[] = [
		{ key: 'bilanz', icon: 'bar-chart-steps', label: 'mannschaft.bilanz' },
		{ key: 'vergleich', icon: 'arrow-left-right', label: 'mannschaft.vergleich' },
		{ key: 'profil', icon: 'speedometer2', label: 'mannschaft.profil' },
		{ key: 'verlauf', icon: 'graph-up', label: 'mannschaft.verlauf' },
		{ key: 'knapp', icon: 'bullseye', label: 'mannschaft.knapp' },
		{ key: 'comeback', icon: 'arrow-repeat', label: 'mannschaft.comeback' }
	];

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
					<a href="/vereine/{mannschaft.club.id}">{mannschaft.club.name}</a>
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
					<Badge color="primary" class="me-2 fs-5">{mannschaft.number}</Badge>
					{mannschaft.club.name}
				</h1>
				<p class="text-muted mb-0">
					<a href="/vereine/{mannschaft.club.id}" class="text-decoration-none text-muted">
						<Icon name="geo-alt" class="me-1" />{mannschaft.club.name}
					</a>
				</p>
				{#if mannschaft.event}
					<p class="text-muted mb-0 small mt-1">
						<Icon name="trophy" class="me-1" />{mannschaft.event.league_name}
						&nbsp;·&nbsp;{mannschaft.event.season}
					</p>
				{:else}
					<p class="text-muted mb-0 small mt-1">{$_('mannschaft.kein_kontext')}</p>
				{/if}
			</div>
			{#if mannschaft.photo_url}
				<button
					type="button"
					class="border-0 p-0 bg-transparent"
					onclick={() => (lightboxOpen = true)}
					title="Vergrößern"
					style="cursor:zoom-in"
				>
					<img
						src={mannschaft.photo_url}
						alt={mannschaft.name}
						class="rounded"
						style="max-height:200px;max-width:300px;object-fit:cover;"
					/>
				</button>
			{/if}
		</div>

		<!-- Beschreibung -->
		{#if mannschaft.description}
			<div class="card mb-4">
				<div class="card-body">
					<div class="rich-content mb-0">{@html DOMPurify.sanitize(mannschaft.description)}</div>
				</div>
			</div>
		{/if}

		<!-- Kader -->
		<div class="card shadow-sm border-0">
			<div class="card-header bg-transparent fw-semibold">
				<Icon name="person-lines-fill" class="me-1" />{$_('mannschaft.kader')}
				<span class="text-muted fw-normal ms-2 small">({mannschaft.members.length})</span>
			</div>
			<div class="card-body">
				{#if mannschaft.members.length === 0}
					<p class="text-muted mb-0">{$_('mannschaft.kein_kader')}</p>
				{:else}
					<ul class="list-unstyled row g-3 mb-0">
						{#each mannschaft.members as m (m.id)}
							<li class="col-12 col-sm-6 col-lg-4 col-xxl-3 kader-item">
								<div class="d-flex align-items-center gap-2">
									<Badge
										color="primary"
										class="fs-6 flex-shrink-0 text-center"
										style="min-width:2.5rem;"
										title={$_('mannschaft.rueckennummer')}
									>
										{m.back_number ?? '—'}
									</Badge>
									<a
										href="/schuetzen/{m.id}"
										class="card flex-grow-1 text-decoration-none shadow-sm kader-card"
									>
										<span class="card-body py-2 px-3 fw-semibold text-truncate"
											>{m.first_name} {m.last_name}</span
										>
									</a>
								</div>
							</li>
						{/each}
					</ul>
				{/if}
			</div>
		</div>

		<!-- Statistiken (nur mit Veranstaltung) -->
		{#if mannschaft.event}
			<div class="card shadow-sm border-0 mt-4">
				<div class="card-header bg-transparent fw-semibold">
					<Icon name="graph-up" class="me-1" />{$_('mannschaft.statistiken')}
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
					{#if activeTab === 'bilanz'}
						<TeamRecord teamId={mannschaft.id} />
					{:else if activeTab === 'vergleich'}
						<TeamComparison
							teamId={mannschaft.id}
							eventId={mannschaft.event.id}
							leagueId={mannschaft.event.league_id}
							{initialOpponentId}
						/>
					{:else if activeTab === 'profil'}
						<TeamResultProfile teamId={mannschaft.id} leagueId={mannschaft.event.league_id} />
					{:else if activeTab === 'verlauf'}
						<TeamStandingsHistory teamId={mannschaft.id} leagueId={mannschaft.event.league_id} />
					{:else if activeTab === 'knapp'}
						<TeamCloseResults teamId={mannschaft.id} />
					{:else}
						<TeamComeback teamId={mannschaft.id} leagueId={mannschaft.event.league_id} />
					{/if}
				</div>
			</div>
		{/if}
	{/if}
</Container>

{#if mannschaft?.photo_url}
	<Modal isOpen={lightboxOpen} toggle={() => (lightboxOpen = false)} size="xl" centered>
		<ModalBody class="p-0 text-center bg-dark rounded">
			<button
				type="button"
				class="border-0 p-0 bg-transparent w-100"
				onclick={() => (lightboxOpen = false)}
				style="cursor:zoom-out"
			>
				<img
					src={mannschaft.photo_url}
					alt={mannschaft.name}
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
	.kader-card:hover {
		background: var(--bs-tertiary-bg);
	}
</style>
