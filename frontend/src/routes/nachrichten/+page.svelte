<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { nachrichtenApi, type Nachricht } from '$lib/api/nachrichten';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import PageHeader from '$lib/components/PageHeader.svelte';
	import { Container, Spinner, Icon } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';

	$effect(() => {
		if (auth.initialized && !auth.isAuthenticated) goto('/login');
	});

	let nachrichten = $state<Nachricht[]>([]);
	let loading = $state(true);
	let loaded = $state(false);

	function istGesendet(n: Nachricht): boolean {
		return n.sender_id === auth.user?.id;
	}

	function kontakt(n: Nachricht): string {
		return istGesendet(n)
			? `${$_('nachrichten.an')}: ${n.empfaenger_username ?? '—'}`
			: `${$_('nachrichten.von')}: ${n.sender_username ?? '—'}`;
	}

	const columns: Column[] = $derived([
		{
			key: 'kontakt',
			label: $_('nachrichten.kontakt'),
			render: (_v, row) => kontakt(row as Nachricht)
		},
		{ key: 'betreff', label: $_('nachrichten.betreff') },
		{
			key: 'erstellt_am',
			label: $_('nachrichten.datum'),
			render: (v) => new Date(v as string).toLocaleString('de-DE')
		},
		{ key: 'status', label: $_('nachrichten.status'), sortable: false }
	]);

	onMount(async () => {
		if (!auth.initialized) return;
		await load();
	});

	$effect(() => {
		if (auth.initialized && auth.isAuthenticated && !loaded) load();
	});

	async function load() {
		loading = true;
		try {
			nachrichten = await nachrichtenApi.list(auth.accessToken!);
			loaded = true;
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	function openNachricht(n: Nachricht) {
		goto(`/nachrichten/${n.id}`);
	}
</script>

<Container xl class="py-4">
	<Breadcrumb items={[{ label: $_('nachrichten.title') }]} />
	<PageHeader
		title={$_('nachrichten.title')}
		createHref="/nachrichten/neu"
		createLabel={$_('nachrichten.neu')}
	/>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if nachrichten.length === 0}
		<p class="text-muted text-center py-4">{$_('nachrichten.leer')}</p>
	{:else}
		<DataTable data={nachrichten} {columns} persistKey="nachrichten">
			{#snippet cell(row, key)}
				{#if key === 'kontakt'}
					<span
						role="button"
						tabindex="0"
						onclick={() => openNachricht(row)}
						onkeydown={(e) => e.key === 'Enter' && openNachricht(row)}
					>
						{kontakt(row)}
					</span>
				{:else if key === 'betreff'}
					<span
						role="button"
						tabindex="0"
						class="fw-semibold"
						onclick={() => openNachricht(row)}
						onkeydown={(e) => e.key === 'Enter' && openNachricht(row)}
					>
						{#if !istGesendet(row) && !row.gelesen_am}
							<Icon name="envelope-fill" class="text-primary me-1" />
						{/if}
						{row.betreff}
					</span>
				{:else if key === 'erstellt_am'}
					<span
						role="button"
						tabindex="0"
						onclick={() => openNachricht(row)}
						onkeydown={(e) => e.key === 'Enter' && openNachricht(row)}
					>
						{new Date(row.erstellt_am).toLocaleString('de-DE')}
					</span>
				{:else if key === 'status'}
					{#if istGesendet(row)}
						<span class="badge bg-secondary-subtle text-secondary-emphasis"
							>{$_('nachrichten.gesendet')}</span
						>
					{:else if row.gelesen_am}
						<span class="badge bg-success-subtle text-success-emphasis"
							>{$_('nachrichten.gelesen')}</span
						>
					{:else}
						<span class="badge bg-primary">{$_('nachrichten.ungelesen')}</span>
					{/if}
				{/if}
			{/snippet}
		</DataTable>
	{/if}
</Container>

<style>
	[role='button'] {
		cursor: pointer;
	}
</style>
