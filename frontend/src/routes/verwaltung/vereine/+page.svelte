<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { vereineApi, type Verein } from '$lib/api/vereinsverwaltung';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import PageHeader from '$lib/components/PageHeader.svelte';
	import { Container, Button, Spinner, Icon, Alert } from '@sveltestrap/sveltestrap';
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
	let deleteTarget = $state<Verein | null>(null);
	let deleting = $state(false);

	const columns: Column[] = $derived([
		{ key: 'name', label: $_('vereine.name') },
		{ key: 'region_name', label: $_('vereine.region') },
		{ key: 'website', label: $_('vereine.website') }
	]);

	// Einmalig laden, sobald Auth bereit ist — nicht an `length === 0` koppeln: bei leerer Liste
	// würde jedes Laden den Effect erneut auslösen (Endlos-Spinner, Issue #129).
	let loaded = false;
	$effect(() => {
		if (auth.initialized && canView && !loaded) {
			loaded = true;
			load();
		}
	});

	async function load() {
		loading = true;
		try {
			vereine = await vereineApi.listVereine(auth.accessToken!);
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
			await vereineApi.deleteVerein(auth.accessToken!, deleteTarget.id);
			vereine = vereine.filter((x) => x.id !== deleteTarget!.id);
			deleteTarget = null;
		} catch (e) {
			toastFromError(e);
			deleteTarget = null;
		} finally {
			deleting = false;
		}
	}
</script>

<Container xl class="py-4">
	<Breadcrumb
		items={[{ label: $_('verwaltung.title'), href: '/verwaltung' }, { label: $_('vereine.title') }]}
	/>
	<PageHeader
		title={$_('vereine.title')}
		createHref={canCreate ? '/verwaltung/vereine/neu' : undefined}
		createLabel={canCreate ? $_('vereine.new') : undefined}
	/>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if vereine.length === 0}
		<Alert color="info" class="d-flex align-items-center justify-content-between flex-wrap gap-2">
			<span>
				<Icon name="info-circle" class="me-2" />{canCreate
					? $_('vereine.empty_hint')
					: $_('vereine.empty_hint_readonly')}
			</span>
			{#if canCreate}
				<Button id="empty-vereine-new" color="success" size="sm" href="/verwaltung/vereine/neu">
					<Icon name="plus-lg" />
					{$_('vereine.new')}
				</Button>
			{/if}
		</Alert>
	{:else}
		<DataTable data={vereine} {columns} persistKey="vereine">
			{#snippet cell(row, key)}
				{#if key === 'website'}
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
				<Button
					id="edit-verein-{row.id}"
					color="outline-primary"
					size="sm"
					href="/verwaltung/vereine/{row.id}"
					class="me-1"
					title={$_('vereine.edit_title')}
				>
					<Icon name="pencil" />
				</Button>
				{#if canDelete}
					<Button
						id="delete-verein-{row.id}"
						color="outline-danger"
						size="sm"
						onclick={() => (deleteTarget = row)}
						title={$_('vereine.confirm_delete_title')}
					>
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
