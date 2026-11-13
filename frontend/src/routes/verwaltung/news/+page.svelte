<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { homepageApi, type NewsBeitragAdmin } from '$lib/api/homepage';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import PageHeader from '$lib/components/PageHeader.svelte';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import { Container, Button, Spinner, Icon, Badge } from '@sveltestrap/sveltestrap';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';

	const isAdmin = $derived(!!auth.user?.is_staff);

	$effect(() => {
		if (auth.initialized && !isAdmin) goto('/verwaltung');
	});

	let beitraege = $state<NewsBeitragAdmin[]>([]);
	let loading = $state(true);
	let loaded = $state(false);
	let deleteTarget = $state<NewsBeitragAdmin | null>(null);
	let deleting = $state(false);

	// Lokales Datum (YYYY-MM-DD) — ein Beitrag mit heutigem Datum gilt als veröffentlicht.
	function heute(): string {
		return new Date().toLocaleDateString('sv-SE');
	}

	function formatDatum(d: string): string {
		return new Date(d).toLocaleDateString('de-DE', {
			day: '2-digit',
			month: '2-digit',
			year: 'numeric'
		});
	}

	const rows = $derived(
		beitraege.map((b) => ({
			...b,
			status: b.veroeffentlicht_am <= heute() ? 'veroeffentlicht' : 'geplant'
		}))
	);

	const columns: Column[] = $derived([
		{ key: 'titel', label: $_('newsadmin.col_titel') },
		{
			key: 'veroeffentlicht_am',
			label: $_('newsadmin.col_datum'),
			render: (v) => formatDatum(String(v))
		},
		{
			key: 'status',
			label: $_('newsadmin.col_status'),
			render: (v) => $_(`newsadmin.status_${String(v)}`)
		}
	]);

	onMount(async () => {
		if (!auth.initialized || !isAdmin) return;
		await load();
	});

	$effect(() => {
		if (auth.initialized && isAdmin && !loaded) load();
	});

	async function load() {
		loading = true;
		try {
			beitraege = await homepageApi.getNewsVerwaltung(auth.accessToken!);
			loaded = true;
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	async function confirmDelete() {
		if (!deleteTarget) return;
		const target = deleteTarget;
		deleting = true;
		try {
			await homepageApi.deleteNews(auth.accessToken!, target.id);
			beitraege = beitraege.filter((b) => b.id !== target.id);
			toasts.success($_('newsadmin.deleted'));
		} catch (e) {
			toastFromError(e);
		} finally {
			deleteTarget = null;
			deleting = false;
		}
	}
</script>

<svelte:head>
	<title>{$_('newsadmin.title')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('newsadmin.title') }
		]}
	/>
	<PageHeader
		title={$_('newsadmin.title')}
		createHref="/verwaltung/news/neu"
		createLabel={$_('newsadmin.new')}
	/>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<DataTable data={rows} {columns} persistKey="news">
			{#snippet cell(row, key)}
				{#if key === 'status'}
					{#if row.status === 'geplant'}
						<Badge color="warning" class="text-dark">{$_('newsadmin.status_geplant')}</Badge>
					{:else}
						<Badge color="success">{$_('newsadmin.status_veroeffentlicht')}</Badge>
					{/if}
				{:else if key === 'veroeffentlicht_am'}
					{formatDatum(row.veroeffentlicht_am)}
				{:else}
					{(row as unknown as Record<string, unknown>)[key] ?? ''}
				{/if}
			{/snippet}
			{#snippet actions(row)}
				<Button
					id="edit-news-{row.id}"
					color="outline-primary"
					size="sm"
					href="/verwaltung/news/{row.id}"
					class="me-1"
					title={$_('newsadmin.edit')}
				>
					<Icon name="pencil" />
				</Button>
				<Button
					id="delete-news-{row.id}"
					color="outline-danger"
					size="sm"
					onclick={() => (deleteTarget = row)}
					title={$_('newsadmin.confirm_delete_title')}
				>
					<Icon name="trash" />
				</Button>
			{/snippet}
		</DataTable>
	{/if}
</Container>

<ConfirmModal
	open={deleteTarget !== null}
	title={$_('newsadmin.confirm_delete_title')}
	message={$_('newsadmin.confirm_delete', { values: { titel: deleteTarget?.titel ?? '' } })}
	loading={deleting}
	onConfirm={confirmDelete}
	onCancel={() => (deleteTarget = null)}
/>
