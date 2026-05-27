<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { goto, replaceState } from '$app/navigation';
	import { publicApi, type PublicVerein } from '$lib/api/public';
	import { Spinner, Alert, Icon } from '@sveltestrap/sveltestrap';
	import VereinSchuetzen from '$lib/components/VereinSchuetzen.svelte';
	import VereinTabellenverlauf from '$lib/components/VereinTabellenverlauf.svelte';

	const vereinId = $derived(Number($page.params.id));

	let verein = $state<PublicVerein | null>(null);
	let loading = $state(true);
	let error = $state('');

	const TABS = ['schuetzen', 'verlauf'] as const;
	type Tab = (typeof TABS)[number];

	let activeTab = $state<Tab>('schuetzen');

	onMount(async () => {
		const tabParam = $page.url.searchParams.get('tab') as Tab | null;
		if (tabParam && TABS.includes(tabParam)) activeTab = tabParam;

		loading = true;
		error = '';
		try {
			verein = await publicApi.getVerein(vereinId);
		} catch {
			error = $_('verein.error_load');
		} finally {
			loading = false;
		}
	});

	function selectTab(tab: Tab) {
		activeTab = tab;
		const url = new URL($page.url);
		url.searchParams.set('tab', tab);
		replaceState(url, {});
	}
</script>

<svelte:head>
	<title>{verein?.name ?? $_('verein.loading')} – BSApp-Liga</title>
</svelte:head>

<div class="container py-4">
	<!-- Breadcrumb -->
	<nav aria-label="breadcrumb" class="mb-3">
		<ol class="breadcrumb">
			<li class="breadcrumb-item">
				<a href="/vereine">{$_('vereine.title')}</a>
			</li>
			<li class="breadcrumb-item active">{verein?.name ?? '…'}</li>
		</ol>
	</nav>

	{#if error}
		<Alert color="danger">{error}</Alert>
	{:else if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if verein}
		<!-- Header -->
		<div class="mb-4">
			<h1 class="mb-1">{verein.name}</h1>
			<p class="text-muted mb-0">
				<Icon name="geo-alt" class="me-1" />{verein.region}
			</p>
		</div>

		<!-- Tabs -->
		<ul class="nav nav-tabs mb-4 flex-nowrap overflow-x-auto">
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
		{#if activeTab === 'schuetzen'}
			<VereinSchuetzen {vereinId} />
		{:else if activeTab === 'verlauf'}
			<VereinTabellenverlauf {vereinId} />
		{/if}
	{/if}
</div>
