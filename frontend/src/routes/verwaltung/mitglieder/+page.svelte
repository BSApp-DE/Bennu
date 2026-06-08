<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { vereineApi, type Vereinsmitglied } from '$lib/api/vereinsverwaltung';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import { Container, Button, Spinner, Icon, Badge } from '@sveltestrap/sveltestrap';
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

	const columns: Column[] = $derived([
		{ key: 'nachname', label: $_('mitglieder.nachname') },
		{ key: 'vorname', label: $_('mitglieder.vorname') },
		{ key: 'mitgliedsnummer', label: $_('mitglieder.mitgliedsnummer') },
		{ key: 'verein_name', label: $_('mitglieder.verein') },
		{ key: 'nationalitaet', label: $_('mitglieder.nationalitaet') },
		{ key: 'beitrittsdatum', label: $_('mitglieder.beitrittsdatum') }
	]);

	onMount(async () => {
		if (!auth.initialized) return;
		await load();
	});

	$effect(() => {
		if (auth.initialized && canView && mitglieder.length === 0) load();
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

<Container class="py-4" style="max-width:960px">
	<Breadcrumb items={[
		{ label: $_('verwaltung.title'), href: '/verwaltung' },
		{ label: $_('mitglieder.title') }
	]} />
	<div class="d-flex justify-content-between align-items-center mb-3">
		<h1 class="h3 mb-0">{$_('mitglieder.title')}</h1>
		{#if canCreate}
			<Button color="success" size="sm" href="/verwaltung/mitglieder/neu">
				<Icon name="plus-lg" class="me-1" />{$_('mitglieder.new')}
			</Button>
		{/if}
	</div>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<DataTable data={mitglieder} {columns}>
			{#snippet cell(row, key)}
				{#if key === 'mitgliedsnummer'}
					<code>{row.mitgliedsnummer}</code>
				{:else if key === 'nationalitaet'}
					<Badge color="secondary">{row.nationalitaet}</Badge>
				{:else}
					{(row as unknown as Record<string, unknown>)[key] ?? ''}
				{/if}
			{/snippet}
			{#snippet actions(row)}
				{#if row.kampfrichter}
					<Icon
						name="person-badge"
						class="text-success me-2"
						title={$_('mitglieder.kampfrichter')}
					/>
				{/if}
				<Button
					color="outline-primary"
					size="sm"
					href="/verwaltung/mitglieder/{row.id}"
					class="me-1"
				>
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
	title={$_('mitglieder.confirm_delete_title')}
	message={$_('mitglieder.confirm_delete', {
		values: { name: deleteTarget ? `${deleteTarget.vorname} ${deleteTarget.nachname}` : '' }
	})}
	loading={deleting}
	onConfirm={confirmDelete}
	onCancel={() => (deleteTarget = null)}
/>
