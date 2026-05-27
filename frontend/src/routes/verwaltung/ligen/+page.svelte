<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { wettkampfApi, type Liga } from '$lib/api/wettkampf';
	import { APIError } from '$lib/api/client';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import { Container, Button, Spinner, Alert, Icon } from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';

	const canView = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.view_liga'))
	);
	const canCreate = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.add_liga'))
	);
	const canDelete = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.delete_liga'))
	);

	$effect(() => {
		if (auth.initialized && !canView) goto('/');
	});

	let ligen = $state<Liga[]>([]);
	let loading = $state(true);
	let loaded = $state(false);
	let error = $state('');
	let deleteTarget = $state<Liga | null>(null);
	let deleting = $state(false);

	const columns: Column[] = $derived([
		{ key: 'name', label: $_('ligen.name') },
		{ key: 'disziplin_name', label: $_('ligen.disziplin') },
		{ key: 'region_name', label: $_('ligen.region') },
		{ key: 'uebergeordnete_liga_name', label: $_('ligen.uebergeordnete_liga') }
	]);

	onMount(async () => {
		if (!auth.initialized) return;
		await load();
	});

	$effect(() => {
		if (auth.initialized && canView && !loaded) load();
	});

	async function load() {
		loading = true;
		error = '';
		try {
			ligen = await wettkampfApi.listLigen(auth.accessToken!);
			loaded = true;
		} catch {
			error = $_('ligen.error_load');
		} finally {
			loading = false;
		}
	}

	async function confirmDelete() {
		if (!deleteTarget) return;
		deleting = true;
		try {
			await wettkampfApi.deleteLiga(auth.accessToken!, deleteTarget.id);
			ligen = ligen.filter((x) => x.id !== deleteTarget!.id);
			deleteTarget = null;
		} catch (e) {
			error =
				e instanceof APIError && e.status === 409
					? $_('ligen.error_delete') + ' (noch in Verwendung)'
					: $_('ligen.error_delete');
			deleteTarget = null;
		} finally {
			deleting = false;
		}
	}
</script>

<Container class="py-4">
	<Breadcrumb items={[
		{ label: $_('verwaltung.title'), href: '/verwaltung' },
		{ label: $_('ligen.title') }
	]} />
	<div class="d-flex justify-content-between align-items-center mb-3">
		<h1 class="h3 mb-0">{$_('ligen.title')}</h1>
		{#if canCreate}
			<Button color="success" size="sm" href="/verwaltung/ligen/neu">
				<Icon name="plus-lg" class="me-1" />{$_('ligen.new')}
			</Button>
		{/if}
	</div>

	{#if error}
		<Alert color="danger" dismissible>{error}</Alert>
	{/if}

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<DataTable data={ligen} {columns}>
			{#snippet cell(row, key)}
				{#if key === 'uebergeordnete_liga_name'}
					{#if row.uebergeordnete_liga_name}
						<span class="text-muted small">{row.uebergeordnete_liga_name}</span>
					{:else}
						<span class="text-muted small">—</span>
					{/if}
				{:else}
					{(row as unknown as Record<string, unknown>)[key] ?? ''}
				{/if}
			{/snippet}
			{#snippet actions(row)}
				<Button color="outline-primary" size="sm" href="/verwaltung/ligen/{row.id}" class="me-1">
					<Icon name="pencil" />
				</Button>
				{#if canDelete}
					<Button color="outline-danger" size="sm" onclick={() => (deleteTarget = row)}>
						<Icon name="trash" />
					</Button>
				{/if}
			{/snippet}
		</DataTable>
	{/if}
</Container>

<ConfirmModal
	open={deleteTarget !== null}
	title={$_('ligen.confirm_delete_title')}
	message={$_('ligen.confirm_delete', { values: { name: deleteTarget?.name ?? '' } })}
	loading={deleting}
	onConfirm={confirmDelete}
	onCancel={() => (deleteTarget = null)}
/>
