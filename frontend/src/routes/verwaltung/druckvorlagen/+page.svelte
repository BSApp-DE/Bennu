<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { druckvorlagenApi, type DruckVorlage, type DokumentTyp } from '$lib/api/druckvorlagen';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import PageHeader from '$lib/components/PageHeader.svelte';
	import {
		Container,
		Button,
		Spinner,
		Icon,
		Tooltip,
		Input,
		FormGroup,
		Label
	} from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import { toastFromError, toasts } from '$lib/stores/toast.svelte';

	const DOKUMENT_TYPEN: DokumentTyp[] = [
		'rueckennummern',
		'lizenzen',
		'setzliste',
		'bogenkontrollliste',
		'meldezettel',
		'ergebnisliste',
		'schusszettel',
		'urkunde'
	];

	// Verwaltungsseite ist zum Anlegen/Bearbeiten/Löschen von Vorlagen gedacht — Drucken selbst
	// läuft unabhängig über andere Seiten (view_druckvorlage reicht dort). Sportleiter/
	// Ausrichter (nur view_druckvorlage) dürfen hier nichts verwalten, daher change_druckvorlage.
	const canView = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_druckvorlage'))
	);
	const canCreate = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.add_druckvorlage'))
	);

	$effect(() => {
		if (auth.initialized && !canView) goto('/');
	});

	let vorlagen = $state<DruckVorlage[]>([]);
	let loading = $state(true);
	let loaded = $state(false);
	let dokumentTypFilter = $state<DokumentTyp | ''>('');
	let deleteTarget = $state<DruckVorlage | null>(null);
	let deleting = $state(false);

	const isOwn = (v: DruckVorlage) => v.owner_id === auth.user?.id;

	const columns: Column[] = $derived([
		{ key: 'name', label: $_('druckvorlagen.name') },
		{ key: 'dokument_typ', label: $_('druckvorlagen.dokument_typ') },
		{ key: 'sichtbarkeit', label: $_('druckvorlagen.sichtbarkeit') }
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
			vorlagen = await druckvorlagenApi.list(auth.accessToken!, dokumentTypFilter || undefined);
			loaded = true;
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	function onFilterChange() {
		loaded = false;
		load();
	}

	async function duplizieren(vorlage: DruckVorlage) {
		try {
			const kopie = await druckvorlagenApi.duplizieren(auth.accessToken!, vorlage.id);
			vorlagen = [...vorlagen, kopie];
			toasts.success($_('druckvorlagen.dupliziert'));
		} catch (e) {
			toastFromError(e);
		}
	}

	async function confirmDelete() {
		if (!deleteTarget) return;
		deleting = true;
		try {
			await druckvorlagenApi.delete(auth.accessToken!, deleteTarget.id);
			vorlagen = vorlagen.filter((x) => x.id !== deleteTarget!.id);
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
			{ label: $_('druckvorlagen.title') }
		]}
	/>
	<PageHeader
		title={$_('druckvorlagen.title')}
		createHref={canCreate ? '/verwaltung/druckvorlagen/neu' : undefined}
		createLabel={canCreate ? $_('druckvorlagen.new') : undefined}
	/>

	<FormGroup class="mb-3" style="max-width: 320px">
		<Label for="filter-dokument-typ">{$_('druckvorlagen.dokument_typ')}</Label>
		<Input
			id="filter-dokument-typ"
			type="select"
			bind:value={dokumentTypFilter}
			on:change={onFilterChange}
		>
			<option value="">{$_('druckvorlagen.alle_typen')}</option>
			{#each DOKUMENT_TYPEN as typ (typ)}
				<option value={typ}>{$_(`druckvorlagen.typ_${typ}`)}</option>
			{/each}
		</Input>
	</FormGroup>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<DataTable data={vorlagen} {columns} persistKey="druckvorlagen">
			{#snippet cell(row, key)}
				{#if key === 'dokument_typ'}
					{$_(`druckvorlagen.typ_${row.dokument_typ}`)}
				{:else if key === 'sichtbarkeit'}
					{$_(`druckvorlagen.sichtbarkeit_${row.sichtbarkeit}`)}
					{#if row.ist_standard}
						<span class="badge bg-secondary ms-1">{$_('druckvorlagen.standard')}</span>
					{/if}
				{:else}
					{(row as unknown as Record<string, unknown>)[key] ?? ''}
				{/if}
			{/snippet}
			{#snippet actions(row)}
				{#if isOwn(row) && !row.ist_standard}
					<Button
						id="edit-druckvorlage-{row.id}"
						color="outline-primary"
						size="sm"
						href="/verwaltung/druckvorlagen/{row.id}"
						class="me-1"
					>
						<Icon name="pencil" />
					</Button>
					<Tooltip target="edit-druckvorlage-{row.id}" delay={500}
						>{$_('druckvorlagen.edit_title')}</Tooltip
					>
				{/if}
				<Button
					id="duplizieren-druckvorlage-{row.id}"
					color="outline-secondary"
					size="sm"
					class="me-1"
					onclick={() => duplizieren(row)}
				>
					<Icon name="files" />
				</Button>
				<Tooltip target="duplizieren-druckvorlage-{row.id}" delay={500}
					>{$_('druckvorlagen.duplizieren')}</Tooltip
				>
				{#if isOwn(row) && !row.ist_standard}
					<Button
						id="delete-druckvorlage-{row.id}"
						color="outline-danger"
						size="sm"
						onclick={() => (deleteTarget = row)}
					>
						<Icon name="trash" />
					</Button>
					<Tooltip target="delete-druckvorlage-{row.id}" delay={500}
						>{$_('druckvorlagen.confirm_delete_title')}</Tooltip
					>
				{/if}
			{/snippet}
		</DataTable>
	{/if}
</Container>

<ConfirmModal
	open={deleteTarget !== null}
	title={$_('druckvorlagen.confirm_delete_title')}
	message={$_('druckvorlagen.confirm_delete', { values: { name: deleteTarget?.name ?? '' } })}
	loading={deleting}
	onConfirm={confirmDelete}
	onCancel={() => (deleteTarget = null)}
/>
