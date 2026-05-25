<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { wettkampfApi, type Veranstaltung } from '$lib/api/wettkampf';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import { Container, Button, Spinner, Alert, Icon, Badge } from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';

	const PHASE_COLORS: Record<number, string> = { 1: 'secondary', 2: 'primary', 3: 'success' };

	const canView = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.view_veranstaltung'))
	);
	const canCreate = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.add_veranstaltung'))
	);
	const canDelete = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.delete_veranstaltung'))
	);

	$effect(() => {
		if (auth.initialized && !canView) goto('/');
	});

	let veranstaltungen = $state<Veranstaltung[]>([]);
	let sportjahre = $state<number[]>([]);
	let selectedJahr = $state<number | null>(null);
	let loading = $state(true);
	let error = $state('');
	let deleteTarget = $state<Veranstaltung | null>(null);
	let deleting = $state(false);

	const columns: Column[] = $derived([
		{ key: 'name', label: $_('veranstaltungen.name') },
		{ key: 'liga_name', label: $_('veranstaltungen.liga') },
		{ key: 'sportjahr', label: $_('veranstaltungen.sportjahr') },
		{ key: 'meldedeadline', label: $_('veranstaltungen.meldedeadline') },
		{ key: 'groesse', label: $_('veranstaltungen.groesse') },
		{ key: 'phase', label: $_('veranstaltungen.phase') }
	]);

	onMount(async () => {
		if (!auth.initialized) return;
		await loadSportjahre();
		await load();
	});

	$effect(() => {
		// Nur auf auth-Statusänderung reagieren, nicht auf loading/error —
		// sonst entsteht ein Loop: load() setzt loading=false → Effect re-triggert → load() wieder...
		if (auth.initialized && canView) load();
	});

	async function loadSportjahre() {
		try {
			sportjahre = await wettkampfApi.listSportjahre(auth.accessToken!);
		} catch {
			// non-critical
		}
	}

	async function load() {
		loading = true;
		error = '';
		try {
			veranstaltungen = await wettkampfApi.listVeranstaltungen(
				auth.accessToken!,
				selectedJahr ?? undefined
			);
		} catch {
			error = $_('veranstaltungen.error_load');
		} finally {
			loading = false;
		}
	}

	async function confirmDelete() {
		if (!deleteTarget) return;
		deleting = true;
		try {
			await wettkampfApi.deleteVeranstaltung(auth.accessToken!, deleteTarget.id);
			veranstaltungen = veranstaltungen.filter((x) => x.id !== deleteTarget!.id);
			deleteTarget = null;
		} catch {
			error = $_('veranstaltungen.error_delete');
			deleteTarget = null;
		} finally {
			deleting = false;
		}
	}

	function phaseLabel(phase: number): string {
		return $_(`veranstaltungen.phase_${phase}`);
	}
</script>

<Container class="py-4">
	<Breadcrumb items={[
		{ label: $_('verwaltung.title'), href: '/verwaltung' },
		{ label: $_('veranstaltungen.title') }
	]} />
	<div class="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
		<h1 class="h3 mb-0">{$_('veranstaltungen.title')}</h1>
		<div class="d-flex gap-2 align-items-center">
			<select
				class="form-select form-select-sm"
				style="width:auto"
				bind:value={selectedJahr}
				onchange={load}
			>
				<option value={null}>{$_('veranstaltungen.all_years')}</option>
				{#each sportjahre as jahr (jahr)}
					<option value={jahr}>{jahr}</option>
				{/each}
			</select>
			{#if canCreate}
				<Button color="success" size="sm" href="/verwaltung/veranstaltungen/neu">
					<Icon name="plus-lg" class="me-1" />{$_('veranstaltungen.new')}
				</Button>
			{/if}
		</div>
	</div>

	{#if error}
		<Alert color="danger" dismissible>{error}</Alert>
	{/if}

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<DataTable data={veranstaltungen} {columns}>
			{#snippet cell(row, key)}
				{#if key === 'phase'}
					<Badge color={PHASE_COLORS[row.phase] ?? 'secondary'}>{phaseLabel(row.phase)}</Badge>
				{:else if key === 'groesse'}
					{row.groesse} Teams
				{:else}
					{(row as unknown as Record<string, unknown>)[key] ?? ''}
				{/if}
			{/snippet}
			{#snippet actions(row)}
				<Button
					color="outline-primary"
					size="sm"
					href="/verwaltung/veranstaltungen/{row.id}"
					class="me-1"
				>
					<Icon name="pencil" />
				</Button>
				{#if canDelete && row.phase !== 3}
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
	title={$_('veranstaltungen.confirm_delete_title')}
	message={$_('veranstaltungen.confirm_delete', { values: { name: deleteTarget?.name ?? '' } })}
	loading={deleting}
	onConfirm={confirmDelete}
	onCancel={() => (deleteTarget = null)}
/>
