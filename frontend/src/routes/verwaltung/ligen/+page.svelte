<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { wettkampfApi, type Liga } from '$lib/api/wettkampf';
	import { APIError } from '$lib/api/client';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import PageHeader from '$lib/components/PageHeader.svelte';
	import { Container, Button, Spinner, Icon, Tooltip } from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import { toastFromError } from '$lib/stores/toast.svelte';

	const canView = $derived(!!(auth.user?.is_staff || auth.hasPermission('wettkampf.view_liga')));
	const canCreate = $derived(!!(auth.user?.is_staff || auth.hasPermission('wettkampf.add_liga')));
	const canDelete = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.delete_liga'))
	);

	$effect(() => {
		if (auth.initialized && !canView) goto('/');
	});

	let ligen = $state<Liga[]>([]);
	let loading = $state(true);
	let loaded = $state(false);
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
		try {
			ligen = await wettkampfApi.listLigen(auth.accessToken!);
			loaded = true;
		} catch (e) {
			toastFromError(e);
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
			if (e instanceof APIError && e.status === 409) {
				toastFromError(e);
			} else {
				toastFromError(e);
			}
			deleteTarget = null;
		} finally {
			deleting = false;
		}
	}
</script>

<Container xl class="py-4">
	<Breadcrumb
		items={[{ label: $_('verwaltung.title'), href: '/verwaltung' }, { label: $_('ligen.title') }]}
	/>
	<PageHeader
		title={$_('ligen.title')}
		createHref={canCreate ? '/verwaltung/ligen/neu' : undefined}
		createLabel={canCreate ? $_('ligen.new') : undefined}
	/>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<DataTable data={ligen} {columns} persistKey="ligen">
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
				<Button
					id="edit-liga-{row.id}"
					color="outline-primary"
					size="sm"
					href="/verwaltung/ligen/{row.id}"
					class="me-1"
				>
					<Icon name="pencil" />
				</Button>
				<Tooltip target="edit-liga-{row.id}" delay={500}>{$_('ligen.edit_title')}</Tooltip>
				{#if canDelete}
					<Button
						id="delete-liga-{row.id}"
						color="outline-danger"
						size="sm"
						onclick={() => (deleteTarget = row)}
					>
						<Icon name="trash" />
					</Button>
					<Tooltip target="delete-liga-{row.id}" delay={500}
						>{$_('ligen.confirm_delete_title')}</Tooltip
					>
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
