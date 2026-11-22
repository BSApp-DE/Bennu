<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { publicApi, type PublicLigaDetail } from '$lib/api/public';
	import DOMPurify from 'dompurify';
	import { Container, Spinner, Icon } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import PublicTabelle from '$lib/components/PublicTabelle.svelte';
	import PublicErgebnisse from '$lib/components/PublicErgebnisse.svelte';
	import PublicStatistiken from '$lib/components/PublicStatistiken.svelte';
	import PublicFinalBaum from '$lib/components/PublicFinalBaum.svelte';
	import LigaBerichteTab from '$lib/components/LigaBerichteTab.svelte';
	import TelegramSubscribeButton from '$lib/components/TelegramSubscribeButton.svelte';

	interface Props {
		ligaId: number;
		tab?: string;
		onTabChange: (tab: string) => void;
		/** Eingebettet (z. B. Detailpanel): ohne Container/Breadcrumb/h1, kompakter Kopf. */
		embedded?: boolean;
		/** Eingebettet: Klick auf die Elternliga (statt Link auf die Seite). */
		onSelectLiga?: (ligaId: number) => void;
	}

	let { ligaId, tab = 'uebersicht', onTabChange, embedded = false, onSelectLiga }: Props = $props();

	const KO_MODUS = 2;

	const PHASE_LABELS: Record<number, string> = { 1: 'Geplant', 2: 'Laufend', 3: 'Abgeschlossen' };

	let liga = $state<PublicLigaDetail | null>(null);
	let loading = $state(true);

	const activeTab = $derived(tab);

	let tabNav = $state<HTMLElement | null>(null);

	function setTab(next: string) {
		onTabChange(next);
	}

	// Aktiven Tab beim Wechsel ins Sichtfeld scrollen (Mobile)
	$effect(() => {
		const _tab = activeTab;
		if (!tabNav) return;
		const active = tabNav.querySelector<HTMLElement>('.nav-link.active');
		active?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' });
	});

	// Lädt bei jedem ligaId-Wechsel neu (die Komponente wird bei gleicher Route nicht neu gemountet).
	// State wird zuerst zurückgesetzt; ein Zähler verwirft veraltete Antworten.
	let requestSeq = 0;
	$effect(() => {
		const id = ligaId;
		const seq = ++requestSeq;
		liga = null;
		loading = true;
		publicApi
			.getLiga(id)
			.then((result) => {
				if (seq === requestSeq) liga = result;
			})
			.catch((e) => {
				if (seq === requestSeq) toastFromError(e);
			})
			.finally(() => {
				if (seq === requestSeq) loading = false;
			});
	});
</script>

{#snippet content()}
	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if liga}
		{#if embedded}
			<div class="d-flex align-items-center gap-3 mb-3">
				{#if liga.logo_url}
					<img src={liga.logo_url} alt={liga.name} class="detail-logo logo-surface" />
				{/if}
				<div class="min-w-0">
					<h2 class="h4 mb-1">{liga.name}</h2>
					<div class="text-muted small">
						<Icon name="geo-alt" class="me-1" />{liga.region_name}
						<span class="mx-2">·</span>
						<Icon name="bullseye" class="me-1" />{liga.discipline_name}
						{#if liga.parent_league_name && liga.parent_league_id !== null}
							{@const parentId = liga.parent_league_id}
							<span class="mx-2">·</span>
							<Icon name="diagram-3" class="me-1" />
							{#if onSelectLiga}
								<button
									type="button"
									class="btn btn-link btn-sm p-0 align-baseline text-muted"
									onclick={() => onSelectLiga(parentId)}
								>
									{liga.parent_league_name}
								</button>
							{:else}
								{liga.parent_league_name}
							{/if}
						{/if}
					</div>
					<div class="mt-2"><TelegramSubscribeButton kind="liga" id={liga.id} /></div>
				</div>
			</div>
		{:else}
			<Breadcrumb
				items={[{ label: $_('ligen_uebersicht.title'), href: '/ligen' }, { label: liga.name }]}
			/>

			<!-- ── Header ─────────────────────────────────────────────────────── -->
			<div class="mb-4">
				<h1 class="h3 mb-1">{liga.name}</h1>
				<div class="text-muted small">
					<Icon name="geo-alt" class="me-1" />{liga.region_name}
					<span class="mx-2">·</span>
					<Icon name="bullseye" class="me-1" />{liga.discipline_name}
					{#if liga.parent_league_name}
						<span class="mx-2">·</span>
						<Icon name="diagram-3" class="me-1" />
						<a href="/ligen/{liga.parent_league_id}" class="text-muted">
							{liga.parent_league_name}
						</a>
					{/if}
				</div>
				<div class="mt-2"><TelegramSubscribeButton kind="liga" id={liga.id} /></div>
			</div>
		{/if}

		<!-- ── Tab-Navigation ─────────────────────────────────────────────── -->
		<ul class="nav nav-tabs tab-scroll mb-4" bind:this={tabNav}>
			<li class="nav-item">
				<button
					type="button"
					class="nav-link"
					class:active={activeTab === 'uebersicht'}
					onclick={() => setTab('uebersicht')}
				>
					<Icon name="house" class="me-1" />{$_('liga_detail.tab_uebersicht')}
				</button>
			</li>
			<li class="nav-item">
				<button
					type="button"
					class="nav-link"
					class:active={activeTab === 'tabelle'}
					onclick={() => setTab('tabelle')}
				>
					<Icon name={liga.mode === KO_MODUS ? 'diagram-2' : 'bar-chart-line'} class="me-1" />
					{liga.mode === KO_MODUS ? $_('liga_detail.tab_bracket') : $_('liga_detail.tab_tabelle')}
				</button>
			</li>
			<li class="nav-item">
				<button
					type="button"
					class="nav-link"
					class:active={activeTab === 'ergebnisse'}
					onclick={() => setTab('ergebnisse')}
				>
					<Icon name="list-ol" class="me-1" />{$_('liga_detail.tab_ergebnisse')}
				</button>
			</li>
			<li class="nav-item">
				<button
					type="button"
					class="nav-link"
					class:active={activeTab === 'statistiken'}
					onclick={() => setTab('statistiken')}
				>
					<Icon name="graph-up" class="me-1" />{$_('liga_detail.tab_statistiken')}
				</button>
			</li>
			<li class="nav-item">
				<button
					type="button"
					class="nav-link"
					class:active={activeTab === 'berichte'}
					onclick={() => setTab('berichte')}
				>
					<Icon name="journal-text" class="me-1" />{$_('liga_detail.tab_berichte')}
				</button>
			</li>
		</ul>

		<!-- ── Tab-Inhalte ────────────────────────────────────────────────── -->
		{#if activeTab === 'uebersicht'}
			<!-- Aktuelle Saison / Wettkampftage -->
			{#if liga.current_event}
				{@const va = liga.current_event}
				<div class="card shadow-sm border-0 mb-4">
					<div class="card-header bg-transparent d-flex justify-content-between align-items-center">
						<span class="fw-semibold">
							<Icon name="calendar3" class="me-2" />{$_('liga_detail.saison')}
							{va.sport_year}/{va.sport_year + 1}
						</span>
						<span
							class="badge"
							class:bg-success={va.phase === 2}
							class:bg-secondary={va.phase !== 2}
						>
							{PHASE_LABELS[va.phase] ?? ''}
						</span>
					</div>

					{#if va.match_days.length === 0}
						<div class="card-body text-muted text-center py-4">
							{$_('liga_detail.keine_wettkampftage')}
						</div>
					{:else}
						<div class="list-group list-group-flush">
							{#each va.match_days as wt (wt.id)}
								{@const isPast = new Date(wt.date) < new Date()}
								<div class="list-group-item px-3 py-3">
									<div class="d-flex align-items-start gap-3">
										<!-- Tag-Badge -->
										<div
											class="tag-badge flex-shrink-0 rounded-3 text-center"
											class:tag-badge--past={isPast}
											class:tag-badge--future={!isPast}
										>
											<div class="tag-nr fw-bold">{wt.day_number}</div>
											<div class="tag-label">{$_('liga_detail.tag')}</div>
										</div>

										<!-- Details -->
										<div class="flex-grow-1 min-w-0">
											<div class="d-flex flex-wrap align-items-baseline gap-2 mb-1">
												<span class="fw-semibold">
													{new Date(wt.date).toLocaleDateString('de-DE', {
														weekday: 'short',
														day: '2-digit',
														month: '2-digit',
														year: 'numeric'
													})}
												</span>
												{#if wt.start_time}
													<span class="text-muted small">
														<Icon name="clock" class="me-1" />{wt.start_time} Uhr
													</span>
												{/if}
											</div>
											{#if wt.location_name}
												<div class="text-muted small">
													<Icon name="geo-alt" class="me-1" />
													{wt.location_name}
													{#if wt.street}· {wt.street}{/if}
													{#if wt.postal_code}· {wt.postal_code}{/if}
												</div>
											{/if}
											{#if wt.location_info}
												<div class="text-muted small mt-1">
													<Icon name="info-circle" class="me-1" />{wt.location_info}
												</div>
											{/if}
											{#if wt.host_name}
												<div class="text-muted small">
													<Icon name="house" class="me-1" />{$_('liga_detail.ausrichter')}:
													{wt.host_name}
												</div>
											{/if}
										</div>

										<!-- Status-Chip -->
										<div class="flex-shrink-0 d-none d-sm-block">
											{#if isPast}
												<span class="badge bg-body-tertiary text-secondary border">
													{$_('liga_detail.durchgefuehrt')}
												</span>
											{:else}
												<span
													class="badge bg-success-subtle text-success border border-success-subtle"
												>
													{$_('liga_detail.geplant')}
												</span>
											{/if}
										</div>
									</div>
								</div>
							{/each}
						</div>
					{/if}
				</div>
			{:else}
				<div class="card shadow-sm border-0 mb-4">
					<div class="card-body text-muted text-center py-5">
						<Icon name="calendar-x" class="d-block mx-auto mb-2 fs-3" />
						{$_('liga_detail.keine_aktuelle_saison')}
					</div>
				</div>
			{/if}

			<!-- Beschreibung -->
			{#if liga.description}
				<div class="card shadow-sm border-0 mb-4">
					<div class="card-body">
						<h2 class="h6 fw-semibold mb-2">
							<Icon name="info-circle" class="me-1" />{$_('liga_detail.beschreibung')}
						</h2>
						<div class="rich-content">{@html DOMPurify.sanitize(liga.description)}</div>
					</div>
				</div>
			{/if}

			<!-- Dateien -->
			{#if liga.files && liga.files.length > 0}
				<div class="card shadow-sm border-0 mb-4">
					<div class="card-body">
						<h2 class="h6 fw-semibold mb-3">
							<Icon name="paperclip" class="me-1" />{$_('liga_detail.dateien')}
						</h2>
						<div class="d-flex flex-wrap gap-2">
							{#each liga.files as d (d.id)}
								<a
									href={`/api/ligen/${ligaId}/dateien/${d.id}/download`}
									class="btn btn-outline-primary btn-sm"
								>
									<Icon name={d.is_pdf ? 'file-earmark-pdf' : 'file-earmark-image'} class="me-1" />
									{d.name}
								</a>
							{/each}
						</div>
					</div>
				</div>
			{/if}
		{:else if activeTab === 'tabelle'}
			{#if liga.mode === KO_MODUS}
				<PublicFinalBaum ligaId={liga.id} />
			{:else}
				<PublicTabelle ligaId={liga.id} />
			{/if}
		{:else if activeTab === 'ergebnisse'}
			<PublicErgebnisse ligaId={liga.id} />
		{:else if activeTab === 'statistiken'}
			<PublicStatistiken ligaId={liga.id} />
		{:else if activeTab === 'berichte'}
			<LigaBerichteTab ligaId={liga.id} />
		{/if}
	{/if}
{/snippet}

{#if embedded}
	{@render content()}
{:else}
	<Container xl class="py-4">
		{@render content()}
	</Container>
{/if}

<style>
	/* Horizontal scrollbare Tab-Leiste — kein Umbruch auf Mobile */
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

	.tag-badge {
		width: 44px;
		min-width: 44px;
		padding: 6px 4px;
		font-size: 0.7rem;
	}
	.tag-badge--past {
		background: var(--bs-secondary-bg);
		color: var(--bs-secondary-color);
	}
	.tag-badge--future {
		background: rgba(var(--bs-success-rgb), 0.12);
		color: var(--bs-success);
	}
	:global([data-bs-theme='dark']) .tag-badge--future {
		color: var(--bs-success-text-emphasis);
	}
	.tag-nr {
		font-size: 1.15rem;
		line-height: 1;
	}
	.tag-label {
		font-size: 0.65rem;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}
	.detail-logo {
		width: 56px;
		height: 56px;
		object-fit: contain;
		flex-shrink: 0;
	}
	.min-w-0 {
		min-width: 0;
	}

	.rich-content :global(h2) {
		font-size: 1.15rem;
		font-weight: 600;
		margin-top: 1rem;
		margin-bottom: 0.4rem;
	}
	.rich-content :global(h3) {
		font-size: 1rem;
		font-weight: 600;
		margin-top: 0.75rem;
		margin-bottom: 0.25rem;
	}
	.rich-content :global(ul),
	.rich-content :global(ol) {
		padding-left: 1.4rem;
		margin-bottom: 0.5rem;
	}
	.rich-content :global(p) {
		margin-bottom: 0.4rem;
	}
	.rich-content :global(p:last-child) {
		margin-bottom: 0;
	}
</style>
