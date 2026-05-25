<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { vereineApi, type Verein } from '$lib/api/vereinsverwaltung';
	import { APIError } from '$lib/api/client';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import { Container, Button, Spinner, Alert, Icon } from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';

	const canView = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.view_verein'))
	);
	const canCreate = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.add_verein'))
	);
	const canDelete = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.delete_verein'))
	);

	$effect(() => {
		if (auth.initialized && !canView) goto('/');
	});

	let vereine = $state<Verein[]>([]);
	let loading = $state(true);
	let error = $state('');
	let deleteTarget = $state<Verein | null>(null);
	let deleting = $state(false);

	const columns: Column[] = $derived([
		{ key: 'name', label: $_('vereine.name') },
		{ key: 'identifier', label: $_('vereine.identifier') },
		{ key: 'region_name', label: $_('vereine.region') },
		{ key: 'website', label: $_('vereine.website') }
	]);

	onMount(async () => {
		if (!auth.initialized) return;
		await load();
	});

	$effect(() => {
		if (auth.initialized && canView && vereine.length === 0 && !error) load();
	});

	async function load() {
		loading = true;
		error = '';
		try {
			vereine = await vereineApi.listVereine(auth.accessToken!);
		} catch {
			error = $_('vereine.error_load');
		} finally {
			loading = false;
		}
	}

	async function confirmDelete() {
		if (!deleteTarget) return;
		deleting = true;
		try {
			await vereineApi.deleteVerein(auth.accessToken!, deleteTarget.id);
			vereine = vereine.filter((x) => x.id !== deleteTarget!.id);
			deleteTarget = null;
		} catch (e) {
			error =
				e instanceof APIError && e.status === 409
					? $_('vereine.error_delete') + ' (noch in Verwendung)'
					: $_('vereine.error_delete');
			deleteTarget = null;
		} finally {
			deleting = false;
		}
	}
</script>

<Container class="py-4">
	<Breadcrumb items={[
		{ label: $_('verwaltung.title'), href: '/verwaltung' },
		{ label: $_('vereine.title') }
	]} />
	<div class="d-flex justify-content-between align-items-center mb-3">
		<h1 class="h3 mb-0">{$_('vereine.title')}</h1>
		{#if canCreate}
			<Button color="success" size="sm" href="/verwaltung/vereine/neu">
				<Icon name="plus-lg" class="me-1" />{$_('vereine.new')}
			</Button>
		{/if}
	</div>

	{#if error}
		<Alert color="danger" dismissible>{error}</Alert>
	{/if}

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<DataTable data={vereine} {columns}>
			{#snippet cell(row, key)}
				{#if key === 'identifier'}
					<code>{row.identifier}</code>
				{:else if key === 'website'}
					{#if row.website}
						<a
							href={row.website}
							target="_blank"
							rel="noreferrer noopener"
							class="text-truncate d-inline-block"
							style="max-width:200px">{row.website}</a
						>
					{/if}
				{:else}
					{(row as unknown as Record<string, unknown>)[key] ?? ''}
				{/if}
			{/snippet}
			{#snippet actions(row)}
				<Button color="outline-primary" size="sm" href="/verwaltung/vereine/{row.id}" class="me-1">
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
	title={$_('vereine.confirm_delete_title')}
	message={$_('vereine.confirm_delete', { values: { name: deleteTarget?.name ?? '' } })}
	loading={deleting}
	onConfirm={confirmDelete}
	onCancel={() => (deleteTarget = null)}
/>
