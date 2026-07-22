<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { untrack } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { wettkampfApi, type Veranstaltung } from '$lib/api/wettkampf';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import PageHeader from '$lib/components/PageHeader.svelte';
	import { Container, Button, Spinner, Icon, Badge, Tooltip } from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import { toastFromError } from '$lib/stores/toast.svelte';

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
	let showAbgeschlossen = $state(false);
	let loading = $state(true);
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

	// Kein separates onMount(loadSportjahre/load) — der $effect unten deckt den
	// initialen Load bereits ab. onMount allein reichte nicht: auth.initialized
	// ist beim ersten Mount praktisch immer noch false (Access-Token lebt nur im
	// Memory, muss bei jedem Reload erst per Cookie-Refresh neu geholt werden),
	// wodurch onMount vorzeitig abbrach, bevor loadSportjahre() je lief (Issue #140).
	// untrack(), damit der Effect nicht auf Reads innerhalb von load()/loadSportjahre()
	// (z.B. auth.accessToken) re-triggert, analog zum DruckModal-Muster (Issue #75/#134).
	$effect(() => {
		if (auth.initialized && canView) {
			untrack(() => {
				loadSportjahre();
				load();
			});
		}
	});

	async function loadSportjahre() {
		try {
			sportjahre = await wettkampfApi.listSportjahre(auth.accessToken!, showAbgeschlossen);
		} catch {
			// non-critical
		}
	}

	async function load() {
		loading = true;
		try {
			veranstaltungen = await wettkampfApi.listVeranstaltungen(
				auth.accessToken!,
				selectedJahr ?? undefined,
				showAbgeschlossen
			);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	async function onToggleAbgeschlossen() {
		await loadSportjahre();
		await load();
	}

	async function confirmDelete() {
		if (!deleteTarget) return;
		deleting = true;
		try {
			await wettkampfApi.deleteVeranstaltung(auth.accessToken!, deleteTarget.id);
			veranstaltungen = veranstaltungen.filter((x) => x.id !== deleteTarget!.id);
			deleteTarget = null;
		} catch (e) {
			toastFromError(e);
			deleteTarget = null;
		} finally {
			deleting = false;
		}
	}

	function phaseLabel(phase: number): string {
		return $_(`veranstaltungen.phase_${phase}`);
	}
</script>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('veranstaltungen.title') }
		]}
	/>
	<PageHeader
		title={$_('veranstaltungen.title')}
		createHref={canCreate ? '/verwaltung/veranstaltungen/neu' : undefined}
		createLabel={canCreate ? $_('veranstaltungen.new') : undefined}
	>
		{#snippet actions()}
			<div class="form-check form-switch d-flex align-items-center">
				<input
					class="form-check-input me-2"
					type="checkbox"
					role="switch"
					id="show-abgeschlossen"
					bind:checked={showAbgeschlossen}
					onchange={onToggleAbgeschlossen}
				/>
				<label class="form-check-label" for="show-abgeschlossen">
					{$_('veranstaltungen.show_abgeschlossen')}
				</label>
			</div>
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
		{/snippet}
	</PageHeader>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<DataTable data={veranstaltungen} {columns} persistKey="veranstaltungen">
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
					id="edit-veranstaltung-{row.id}"
					color="outline-primary"
					size="sm"
					href="/verwaltung/veranstaltungen/{row.id}"
					class="me-1"
				>
					<Icon name="pencil" />
				</Button>
				<Tooltip target="edit-veranstaltung-{row.id}" delay={500}
					>{$_('veranstaltungen.edit_title')}</Tooltip
				>
				{#if canDelete && row.phase !== 3}
					<Button
						id="delete-veranstaltung-{row.id}"
						color="outline-danger"
						size="sm"
						onclick={() => (deleteTarget = row)}
					>
						<Icon name="trash" />
					</Button>
					<Tooltip target="delete-veranstaltung-{row.id}" delay={500}
						>{$_('veranstaltungen.confirm_delete_title')}</Tooltip
					>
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
