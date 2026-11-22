<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { homepageApi, type AboutEntryAdmin } from '$lib/api/homepage';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import PageHeader from '$lib/components/PageHeader.svelte';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import { Container, Button, Spinner, Icon } from '@sveltestrap/sveltestrap';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';

	const isAdmin = $derived(!!auth.user?.is_staff);

	$effect(() => {
		if (auth.initialized && !isAdmin) goto('/verwaltung');
	});

	let entries = $state<AboutEntryAdmin[]>([]);
	let loading = $state(true);
	let loaded = $state(false);
	let deleteTarget = $state<AboutEntryAdmin | null>(null);
	let deleting = $state(false);

	function formatDatum(d: string): string {
		const [y, m, day] = d.split('-').map(Number);
		return new Date(y, m - 1, day).toLocaleDateString('de-DE', {
			day: '2-digit',
			month: '2-digit',
			year: 'numeric'
		});
	}

	const columns: Column[] = $derived([
		{ key: 'date', label: $_('aboutadmin.col_datum'), render: (v) => formatDatum(String(v)) },
		{ key: 'title', label: $_('aboutadmin.col_titel') }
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
			entries = await homepageApi.getAboutVerwaltung(auth.accessToken!);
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
			await homepageApi.deleteAbout(auth.accessToken!, target.id);
			entries = entries.filter((e) => e.id !== target.id);
			toasts.success($_('aboutadmin.deleted'));
		} catch (e) {
			toastFromError(e);
		} finally {
			deleteTarget = null;
			deleting = false;
		}
	}
</script>

<svelte:head>
	<title>{$_('aboutadmin.title')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('aboutadmin.title') }
		]}
	/>
	<PageHeader
		title={$_('aboutadmin.title')}
		createHref="/verwaltung/about/neu"
		createLabel={$_('aboutadmin.new')}
	/>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<DataTable data={entries} {columns} persistKey="about">
			{#snippet cell(row, key)}
				{#if key === 'date'}
					{formatDatum(row.date)}
				{:else}
					{(row as unknown as Record<string, unknown>)[key] ?? ''}
				{/if}
			{/snippet}
			{#snippet actions(row)}
				<Button
					id="edit-about-{row.id}"
					color="outline-primary"
					size="sm"
					href="/verwaltung/about/{row.id}"
					class="me-1"
					title={$_('aboutadmin.edit')}
				>
					<Icon name="pencil" />
				</Button>
				<Button
					id="delete-about-{row.id}"
					color="outline-danger"
					size="sm"
					onclick={() => (deleteTarget = row)}
					title={$_('aboutadmin.confirm_delete_title')}
				>
					<Icon name="trash" />
				</Button>
			{/snippet}
		</DataTable>
	{/if}
</Container>

<ConfirmModal
	open={deleteTarget !== null}
	title={$_('aboutadmin.confirm_delete_title')}
	message={$_('aboutadmin.confirm_delete', { values: { titel: deleteTarget?.title ?? '' } })}
	loading={deleting}
	onConfirm={confirmDelete}
	onCancel={() => (deleteTarget = null)}
/>
