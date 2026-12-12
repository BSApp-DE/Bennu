<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { goto, replaceState } from '$app/navigation';
	import { publicApi, type PublicVerein } from '$lib/api/public';
	import { Container, Spinner, Icon } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import DOMPurify from 'dompurify';
	import VereinSchuetzen from '$lib/components/VereinSchuetzen.svelte';
	import VereinTabellenverlauf from '$lib/components/VereinTabellenverlauf.svelte';
	import TelegramSubscribeButton from '$lib/components/TelegramSubscribeButton.svelte';

	const vereinId = $derived(Number($page.params.id));

	let verein = $state<PublicVerein | null>(null);
	let loading = $state(true);

	const TABS = ['info', 'schuetzen', 'verlauf'] as const;
	type Tab = (typeof TABS)[number];

	let activeTab = $state<Tab>('info');

	onMount(async () => {
		const tabParam = $page.url.searchParams.get('tab') as Tab | null;
		if (tabParam && TABS.includes(tabParam)) activeTab = tabParam;

		loading = true;
		try {
			verein = await publicApi.getVerein(vereinId);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});

	function safeUrl(url: string): string | null {
		return /^https?:\/\//i.test(url) ? url : null;
	}

	function selectTab(tab: Tab) {
		activeTab = tab;
		const url = new URL($page.url);
		url.searchParams.set('tab', tab);
		replaceState(url, {});
	}
</script>

<svelte:head>
	<title>{verein?.name ?? $_('verein.loading')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<!-- Breadcrumb -->
	<nav aria-label="breadcrumb" class="mb-3">
		<ol class="breadcrumb">
			<li class="breadcrumb-item">
				<a href="/vereine">{$_('vereine.title')}</a>
			</li>
			<li class="breadcrumb-item active">{verein?.name ?? '…'}</li>
		</ol>
	</nav>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if verein}
		<!-- Header -->
		<div class="mb-4">
			<h1 class="mb-1">{verein.name}</h1>
			<p class="text-muted mb-0">
				<Icon name="geo-alt" class="me-1" />{verein.region}
			</p>
			<div class="mt-2"><TelegramSubscribeButton kind="verein" id={verein.id} /></div>
		</div>

		<!-- Tabs -->
		<ul class="nav nav-tabs mb-4 flex-nowrap overflow-x-auto">
			<li class="nav-item">
				<button
					type="button"
					class="nav-link text-nowrap"
					class:active={activeTab === 'info'}
					onclick={() => selectTab('info')}
				>
					<Icon name="info-circle" class="me-1" />
					{$_('verein.tab_info')}
				</button>
			</li>
			<li class="nav-item">
				<button
					type="button"
					class="nav-link text-nowrap"
					class:active={activeTab === 'schuetzen'}
					onclick={() => selectTab('schuetzen')}
				>
					<Icon name="person-lines-fill" class="me-1" />
					{$_('verein.tab_schuetzen')}
				</button>
			</li>
			<li class="nav-item">
				<button
					type="button"
					class="nav-link text-nowrap"
					class:active={activeTab === 'verlauf'}
					onclick={() => selectTab('verlauf')}
				>
					<Icon name="graph-up" class="me-1" />
					{$_('verein.tab_verlauf')}
				</button>
			</li>
		</ul>

		<!-- Tab-Inhalt -->
		{#if activeTab === 'info'}
			<!-- Info-Card -->
			<div class="card mb-4">
				<div class="card-header fw-semibold">
					<Icon name="info-circle" class="me-1" />{$_('verein.tab_info')}
				</div>
				<div class="card-body">
					<div class="d-flex gap-4 align-items-start">
						<div class="flex-grow-1">
							{#if verein.description}
								<div class="rich-content mb-4">
									{@html DOMPurify.sanitize(verein.description)}
								</div>
							{/if}

							{#if verein.website || verein.email || verein.founded}
								<dl class="row mb-0">
									{#if verein.website && safeUrl(verein.website)}
										<dt class="col-sm-3">{$_('verein.info_website')}</dt>
										<dd class="col-sm-9">
											<a href={safeUrl(verein.website)!} target="_blank" rel="noopener noreferrer">
												{verein.website}
											</a>
										</dd>
									{/if}
									{#if verein.email}
										<dt class="col-sm-3">{$_('verein.info_email')}</dt>
										<dd class="col-sm-9">
											<a href="mailto:{verein.email}">{verein.email}</a>
										</dd>
									{/if}
									{#if verein.founded}
										<dt class="col-sm-3">{$_('verein.info_gegruendet')}</dt>
										<dd class="col-sm-9">{verein.founded}</dd>
									{/if}
								</dl>
							{:else if !verein.description}
								<p class="text-muted mb-0">{$_('verein.info_keine_info')}</p>
							{/if}
						</div>
						{#if verein.logo_url}
							<img
								src={verein.logo_url}
								alt={verein.name}
								class="rounded flex-shrink-0 logo-surface"
								style="width:96px;height:96px;object-fit:contain;"
							/>
						{/if}
					</div>
				</div>
			</div>

			<!-- Mannschafts-Übersicht -->
			<div class="card">
				<div class="card-header fw-semibold">
					<Icon name="people" class="me-1" />{$_('verein.info_mannschaften')}
				</div>
				<div class="card-body p-0">
					{#if verein.teams.length === 0}
						<p class="text-muted m-3">{$_('verein.info_keine_mannschaften')}</p>
					{:else}
						<div class="table-responsive">
							<table class="table table-striped table-hover mb-0">
								<thead>
									<tr>
										<th>{$_('verein.info_nummer')}</th>
										<th>{$_('verein.info_liga')}</th>
										<th>{$_('verein.info_saison')}</th>
									</tr>
								</thead>
								<tbody>
									{#each verein.teams as m (m.id)}
										<tr>
											<td>
												<a href="/mannschaften/{m.id}" class="text-decoration-none fw-semibold">
													{m.number}
												</a>
											</td>
											<td>
												<a href="/mannschaften/{m.id}" class="text-decoration-none">
													{m.event.league_name}
												</a>
											</td>
											<td>{m.event.season}</td>
										</tr>
									{/each}
								</tbody>
							</table>
						</div>
					{/if}
				</div>
			</div>
		{:else if activeTab === 'schuetzen'}
			<VereinSchuetzen {vereinId} />
		{:else if activeTab === 'verlauf'}
			<VereinTabellenverlauf {vereinId} />
		{/if}
	{/if}
</Container>
