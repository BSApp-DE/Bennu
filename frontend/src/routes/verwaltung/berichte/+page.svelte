<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { homepageApi, type LigaBerichtAdmin } from '$lib/api/homepage';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import PageHeader from '$lib/components/PageHeader.svelte';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import { Container, Button, Spinner, Icon, Badge } from '@sveltestrap/sveltestrap';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';

	// Positiver Rollen-Check: Admin hat alle Permissions, daher is_staff || change_liga.
	const canManage = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga'))
	);

	$effect(() => {
		if (auth.initialized && !canManage) goto('/verwaltung');
	});

	let berichte = $state<LigaBerichtAdmin[]>([]);
	let loading = $state(true);
	let loaded = $state(false);
	let deleteTarget = $state<LigaBerichtAdmin | null>(null);
	let deleting = $state(false);
	let ligaFilter = $state('');

	// Lokales Datum (YYYY-MM-DD) — ein Bericht mit heutigem Datum gilt als veröffentlicht.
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

	function formatZeitpunkt(d: string): string {
		return new Date(d).toLocaleString('de-DE', {
			day: '2-digit',
			month: '2-digit',
			year: 'numeric',
			hour: '2-digit',
			minute: '2-digit'
		});
	}

	function bearbeitet(b: LigaBerichtAdmin): string {
		return `${b.zuletzt_bearbeitet_von_name ?? $_('berichteadmin.unbekannt')}, ${formatZeitpunkt(b.zuletzt_bearbeitet_am)}`;
	}

	const ligen = $derived(
		[...new Map(berichte.map((b) => [b.liga_id, b.liga_name])).entries()]
			.map(([id, name]) => ({ id, name }))
			.sort((a, b) => a.name.localeCompare(b.name, 'de'))
	);

	const rows = $derived(
		berichte
			.filter((b) => !ligaFilter || String(b.liga_id) === ligaFilter)
			.map((b) => ({
				...b,
				status: b.veroeffentlicht_am <= heute() ? 'veroeffentlicht' : 'geplant',
				bearbeitet: bearbeitet(b),
				autor: b.autor || '—'
			}))
	);

	const columns: Column[] = $derived([
		{ key: 'titel', label: $_('berichteadmin.col_titel') },
		{ key: 'liga_name', label: $_('berichteadmin.col_liga') },
		{ key: 'autor', label: $_('berichteadmin.col_autor') },
		{
			key: 'veroeffentlicht_am',
			label: $_('berichteadmin.col_datum'),
			render: (v) => formatDatum(String(v))
		},
		{
			key: 'status',
			label: $_('berichteadmin.col_status'),
			render: (v) => $_(`berichteadmin.status_${String(v)}`)
		},
		{ key: 'bearbeitet', label: $_('berichteadmin.col_bearbeitet') }
	]);

	onMount(async () => {
		if (!auth.initialized || !canManage) return;
		await load();
	});

	$effect(() => {
		if (auth.initialized && canManage && !loaded) load();
	});

	async function load() {
		loading = true;
		try {
			berichte = await homepageApi.getLigaBerichteVerwaltung(auth.accessToken!);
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
			await homepageApi.deleteLigaBericht(auth.accessToken!, target.id);
			berichte = berichte.filter((b) => b.id !== target.id);
			toasts.success($_('berichteadmin.deleted'));
		} catch (e) {
			toastFromError(e);
		} finally {
			deleteTarget = null;
			deleting = false;
		}
	}
</script>

<svelte:head>
	<title>{$_('berichteadmin.title')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('berichteadmin.title') }
		]}
	/>
	<PageHeader
		title={$_('berichteadmin.title')}
		createHref="/verwaltung/berichte/neu"
		createLabel={$_('berichteadmin.new')}
	/>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		{#if ligen.length > 1}
			<div class="mb-3" style="max-width: 320px">
				<label for="liga-filter" class="form-label small text-muted mb-1">
					{$_('berichteadmin.filter_liga')}
				</label>
				<select
					id="liga-filter"
					class="form-select form-select-sm"
					value={ligaFilter}
					onchange={(e) => (ligaFilter = e.currentTarget.value)}
				>
					<option value="">{$_('berichteadmin.filter_alle')}</option>
					{#each ligen as l (l.id)}
						<option value={String(l.id)}>{l.name}</option>
					{/each}
				</select>
			</div>
		{/if}
		<DataTable data={rows} {columns} persistKey="berichte">
			{#snippet cell(row, key)}
				{#if key === 'status'}
					{#if row.status === 'geplant'}
						<Badge color="warning" class="text-dark">{$_('berichteadmin.status_geplant')}</Badge>
					{:else}
						<Badge color="success">{$_('berichteadmin.status_veroeffentlicht')}</Badge>
					{/if}
				{:else if key === 'veroeffentlicht_am'}
					{formatDatum(row.veroeffentlicht_am)}
				{:else}
					{(row as unknown as Record<string, unknown>)[key] ?? ''}
				{/if}
			{/snippet}
			{#snippet actions(row)}
				<Button
					id="edit-bericht-{row.id}"
					color="outline-primary"
					size="sm"
					href="/verwaltung/berichte/{row.id}"
					class="me-1"
					title={$_('berichteadmin.edit')}
				>
					<Icon name="pencil" />
				</Button>
				<Button
					id="delete-bericht-{row.id}"
					color="outline-danger"
					size="sm"
					onclick={() => (deleteTarget = row)}
					title={$_('berichteadmin.confirm_delete_title')}
				>
					<Icon name="trash" />
				</Button>
			{/snippet}
		</DataTable>
	{/if}
</Container>

<ConfirmModal
	open={deleteTarget !== null}
	title={$_('berichteadmin.confirm_delete_title')}
	message={$_('berichteadmin.confirm_delete', { values: { titel: deleteTarget?.titel ?? '' } })}
	loading={deleting}
	onConfirm={confirmDelete}
	onCancel={() => (deleteTarget = null)}
/>
