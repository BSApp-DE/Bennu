<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { vereineApi, type Vereinsmitglied } from '$lib/api/vereinsverwaltung';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import PageHeader from '$lib/components/PageHeader.svelte';
	import { Container, Button, Spinner, Icon, Alert, Badge } from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';

	const canView = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.view_vereinsmitglied'))
	);
	const canCreate = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.add_vereinsmitglied'))
	);
	const canDelete = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.delete_vereinsmitglied'))
	);

	$effect(() => {
		if (auth.initialized && !canView) goto('/');
	});

	let mitglieder = $state<Vereinsmitglied[]>([]);
	let loading = $state(true);
	let deleteTarget = $state<Vereinsmitglied | null>(null);
	let deleting = $state(false);
	// DSGVO-gelöschte Mitglieder (Status `dsgvo_geloescht_am`, gesetzt von delete_mitglied in
	// vereinsverwaltung/api.py, Issue #92 — nicht mehr am Präfix der Mitgliedsnummer erkannt)
	// standardmäßig ausblenden — rein clientseitiger Filter, kein Persist über Reloads (Issue #23).
	let showAnonymisierte = $state(false);
	const visibleMitglieder = $derived(
		showAnonymisierte ? mitglieder : mitglieder.filter((m) => m.dsgvo_geloescht_am == null)
	);

	const columns: Column[] = $derived([
		{ key: 'nachname', label: $_('mitglieder.nachname') },
		{ key: 'vorname', label: $_('mitglieder.vorname') },
		{ key: 'verein_name', label: $_('mitglieder.verein') },
		{ key: 'nationalitaet', label: $_('mitglieder.nationalitaet') },
		{ key: 'beitrittsdatum', label: $_('mitglieder.beitrittsdatum') }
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
			mitglieder = await vereineApi.listMitglieder(auth.accessToken!);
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
			const result = await vereineApi.deleteMitglied(auth.accessToken!, deleteTarget.id);
			if (result?.status === 'anonymisiert') {
				toasts.warning(result.message);
				await load(); // Anonymisierte Daten neu laden
			} else {
				mitglieder = mitglieder.filter((x) => x.id !== deleteTarget!.id);
			}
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
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('mitglieder.title') }
		]}
	/>
	<PageHeader
		title={$_('mitglieder.title')}
		createHref={canCreate ? '/verwaltung/mitglieder/neu' : undefined}
		createLabel={canCreate ? $_('mitglieder.new') : undefined}
	/>

	<div class="form-check form-switch d-flex align-items-center mb-3">
		<input
			class="form-check-input me-2"
			type="checkbox"
			role="switch"
			id="show-anonymisierte"
			bind:checked={showAnonymisierte}
		/>
		<label class="form-check-label" for="show-anonymisierte">
			{$_('mitglieder.show_anonymized')}
		</label>
	</div>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if mitglieder.length === 0}
		<Alert color="info" class="d-flex align-items-center justify-content-between flex-wrap gap-2">
			<span>
				<Icon name="info-circle" class="me-2" />{canCreate
					? $_('mitglieder.empty_hint')
					: $_('mitglieder.empty_hint_readonly')}
			</span>
			{#if canCreate}
				<Button
					id="empty-mitglieder-new"
					color="success"
					size="sm"
					href="/verwaltung/mitglieder/neu"
				>
					<Icon name="plus-lg" />
					{$_('mitglieder.new')}
				</Button>
			{/if}
		</Alert>
	{:else}
		<DataTable data={visibleMitglieder} {columns} persistKey="mitglieder">
			{#snippet cell(row, key)}
				{#if key === 'nationalitaet'}
					<Badge color="secondary">{row.nationalitaet}</Badge>
				{:else}
					{(row as unknown as Record<string, unknown>)[key] ?? ''}
				{/if}
			{/snippet}
			{#snippet actions(row)}
				<Button
					id="edit-mitglied-{row.id}"
					color="outline-primary"
					size="sm"
					href="/verwaltung/mitglieder/{row.id}"
					class="me-1"
					title={$_('mitglieder.edit_title')}
				>
					<Icon name="pencil" />
				</Button>
				{#if canDelete}
					<Button
						id="delete-mitglied-{row.id}"
						color="outline-danger"
						size="sm"
						onclick={() => (deleteTarget = row)}
						title={$_('mitglieder.confirm_delete_title')}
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
	title={$_('mitglieder.confirm_delete_title')}
	message={$_('mitglieder.confirm_delete', {
		values: { name: deleteTarget ? `${deleteTarget.vorname} ${deleteTarget.nachname}` : '' }
	})}
	loading={deleting}
	onConfirm={confirmDelete}
	onCancel={() => (deleteTarget = null)}
/>
