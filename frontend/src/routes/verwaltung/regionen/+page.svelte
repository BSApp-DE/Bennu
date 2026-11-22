<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { auth } from '$lib/stores/auth.svelte';
	import { goto } from '$app/navigation';
	import {
		vereineApi,
		type Region,
		type RegionCreateData,
		type RegionUpdateData
	} from '$lib/api/vereinsverwaltung';
	import {
		Container,
		Spinner,
		Button,
		Icon,
		Modal,
		ModalHeader,
		ModalBody,
		ModalFooter,
		FormGroup,
		Label,
		Input
	} from '@sveltestrap/sveltestrap';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';

	// Only Ligaleiter (upload_region_logo) or Admin
	const canAccess = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga'))
	);
	// Anlegen/Bearbeiten/Löschen von Regionen selbst ist Admin-only
	const canManageRegionen = $derived(!!auth.user?.is_staff);

	$effect(() => {
		if (auth.initialized && !canAccess) goto('/verwaltung');
	});

	// ── State ─────────────────────────────────────────────────────────────────
	let regionen = $state<Region[]>([]);
	let loading = $state(true);
	let loaded = $state(false);

	// Per-Region upload/delete state
	let uploading = $state<Record<number, boolean>>({});
	let deleting = $state<Record<number, boolean>>({});
	let fileInputs = $state<Record<number, HTMLInputElement | null>>({});

	// ── Load ──────────────────────────────────────────────────────────────────
	onMount(async () => {
		if (!auth.initialized) return;
		await loadRegionen();
	});

	$effect(() => {
		if (auth.initialized && canAccess && !loaded) loadRegionen();
	});

	async function loadRegionen() {
		loading = true;
		try {
			regionen = await vereineApi.listRegionen(auth.accessToken!);
			loaded = true;
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	// ── Logo Actions ──────────────────────────────────────────────────────────
	async function onLogoFileSelected(e: Event, regionId: number) {
		const file = (e.target as HTMLInputElement).files?.[0];
		if (!file) return;
		if (file.size > 2 * 1024 * 1024) {
			toasts.error($_('regionen.logo_error_size'));
			(e.target as HTMLInputElement).value = '';
			return;
		}
		uploading = { ...uploading, [regionId]: true };
		try {
			const updated = await vereineApi.uploadRegionLogo(auth.accessToken!, regionId, file);
			regionen = regionen.map((r) =>
				r.id === regionId ? { ...r, logo_url: updated.logo_url } : r
			);
		} catch (e) {
			toastFromError(e);
		} finally {
			uploading = { ...uploading, [regionId]: false };
			const input = fileInputs[regionId];
			if (input) input.value = '';
		}
	}

	async function removeLogo(regionId: number) {
		deleting = { ...deleting, [regionId]: true };
		try {
			await vereineApi.deleteRegionLogo(auth.accessToken!, regionId);
			regionen = regionen.map((r) => (r.id === regionId ? { ...r, logo_url: null } : r));
		} catch (e) {
			toastFromError(e);
		} finally {
			deleting = { ...deleting, [regionId]: false };
		}
	}

	// ── Create/Edit Modal ────────────────────────────────────────────────────
	// Zwei getrennte Modal-Instanzen statt einer wiederverwendeten (Issue #18):
	// Sveltestraps Modal setzt seine interne _isMounted-Flag beim outroend-Event
	// unbedingt zurück auf false, ohne zu prüfen ob isOpen inzwischen (durch
	// schnelles Wiederöffnen derselben Instanz) bereits wieder true ist. Bei
	// Anlegen->sofort-Bearbeiten derselben Modal-Instanz blieb der Dialog-Inhalt
	// dadurch dauerhaft unsichtbar, während der Backdrop (folgt isOpen direkt)
	// sichtbar blieb.
	let createRegionModalOpen = $state(false);
	let editRegionModalOpen = $state(false);
	let editingRegion = $state<Region | null>(null);
	let formName = $state('');
	let formKuerzel = $state('');
	let formTyp = $state('');
	let formUebergeordnet = $state<number | null>(null);
	let saving = $state(false);

	const regionTypOptions = $derived(
		[...new Set(regionen.map((r) => r.region_type).filter((t) => t.trim().length > 0))].sort()
	);

	function getDescendantIds(regionId: number): number[] {
		const ids: number[] = [];
		const stack = [regionId];
		while (stack.length > 0) {
			const current = stack.pop()!;
			for (const r of regionen) {
				if (r.region_parent_id === current && !ids.includes(r.id)) {
					ids.push(r.id);
					stack.push(r.id);
				}
			}
		}
		return ids;
	}

	const parentOptions = $derived.by(() => {
		if (!editingRegion) return regionen;
		const excluded = getDescendantIds(editingRegion.id);
		excluded.push(editingRegion.id);
		return regionen.filter((r) => !excluded.includes(r.id));
	});

	function openCreateRegion() {
		editingRegion = null;
		formName = '';
		formKuerzel = '';
		formTyp = '';
		formUebergeordnet = null;
		createRegionModalOpen = true;
	}

	function openEditRegion(region: Region) {
		editingRegion = region;
		formName = region.region_name;
		formKuerzel = region.region_abbreviation;
		formTyp = region.region_type;
		formUebergeordnet = region.region_parent_id;
		editRegionModalOpen = true;
	}

	async function saveRegion() {
		saving = true;
		try {
			if (editingRegion) {
				const data: RegionUpdateData = {
					region_name: formName,
					region_abbreviation: formKuerzel,
					region_type: formTyp,
					region_parent_id: formUebergeordnet
				};
				const updated = await vereineApi.updateRegion(auth.accessToken!, editingRegion.id, data);
				regionen = regionen.map((r) => (r.id === updated.id ? updated : r));
			} else {
				const data: RegionCreateData = {
					region_name: formName,
					region_abbreviation: formKuerzel,
					region_type: formTyp,
					region_parent_id: formUebergeordnet
				};
				const created = await vereineApi.createRegion(auth.accessToken!, data);
				regionen = [...regionen, created].sort((a, b) =>
					a.region_name.localeCompare(b.region_name)
				);
			}
			toasts.success($_(editingRegion ? 'regionen.updated' : 'regionen.created'));
			createRegionModalOpen = false;
			editRegionModalOpen = false;
		} catch (e) {
			toastFromError(e);
		} finally {
			saving = false;
		}
	}

	// ── Delete Confirm Modal ─────────────────────────────────────────────────
	let deleteRegionOpen = $state(false);
	let deleteRegionTarget = $state<Region | null>(null);
	let deletingRegion = $state(false);

	function openDeleteRegion(region: Region) {
		deleteRegionTarget = region;
		deleteRegionOpen = true;
	}

	async function executeDeleteRegion() {
		if (!deleteRegionTarget) return;
		deletingRegion = true;
		try {
			await vereineApi.deleteRegion(auth.accessToken!, deleteRegionTarget.id);
			regionen = regionen.filter((r) => r.id !== deleteRegionTarget!.id);
			toasts.success($_('regionen.deleted'));
			deleteRegionOpen = false;
			deleteRegionTarget = null;
		} catch (e) {
			toastFromError(e);
		} finally {
			deletingRegion = false;
		}
	}
</script>

<svelte:head>
	<title>{$_('regionen.title')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('regionen.title') }
		]}
	/>
	<div class="mb-4 d-flex justify-content-between align-items-start flex-wrap gap-2">
		<div>
			<h1 class="h3 mb-0">{$_('regionen.title')}</h1>
			<p class="text-muted small mb-0">{$_('regionen.subtitle')}</p>
		</div>
		{#if canManageRegionen}
			<Button color="success" size="sm" onclick={openCreateRegion}>
				<Icon name="plus-lg" class="me-1" />{$_('regionen.create')}
			</Button>
		{/if}
	</div>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if regionen.length === 0}
		<p class="text-muted text-center py-5">{$_('regionen.no_regionen')}</p>
	{:else}
		<div class="row g-3">
			{#each regionen as region (region.id)}
				<div class="col-12 col-sm-6 col-md-4 col-xl-3">
					<div class="card border-0 shadow-sm h-100">
						<div class="card-body">
							<!-- Region info -->
							<div class="d-flex align-items-center gap-3 mb-3">
								{#if region.logo_url}
									<img
										src={region.logo_url}
										alt={region.region_name}
										class="region-logo logo-surface"
									/>
								{:else}
									<div class="region-logo-placeholder text-secondary">
										<Icon name="geo-alt" style="font-size: 2rem;" />
									</div>
								{/if}
								<div class="flex-grow-1 overflow-hidden">
									<div class="fw-semibold region-name">{region.region_name}</div>
									{#if region.region_abbreviation}
										<div class="text-muted small">{region.region_abbreviation}</div>
									{/if}
								</div>
								{#if canManageRegionen}
									<div class="d-flex gap-1 flex-shrink-0">
										<Button
											id="edit-region-{region.id}"
											color="outline-primary"
											size="sm"
											onclick={() => openEditRegion(region)}
											title={$_('regionen.edit')}
										>
											<Icon name="pencil" />
										</Button>
										<Button
											id="delete-region-{region.id}"
											color="outline-danger"
											size="sm"
											onclick={() => openDeleteRegion(region)}
											title={$_('regionen.delete')}
										>
											<Icon name="trash" />
										</Button>
									</div>
								{/if}
							</div>

							<!-- Logo actions -->
							<div class="d-flex gap-2 flex-wrap">
								<label class="btn btn-success btn-sm mb-0" class:disabled={uploading[region.id]}>
									{#if uploading[region.id]}
										<Spinner size="sm" class="me-1" />
									{:else}
										<Icon name="upload" class="me-1" />
									{/if}
									{$_('regionen.logo_upload')}
									<input
										type="file"
										accept="image/jpeg,image/png,image/webp,image/svg+xml,image/gif"
										class="d-none"
										bind:this={fileInputs[region.id]}
										onchange={(e) => onLogoFileSelected(e, region.id)}
									/>
								</label>
								{#if region.logo_url}
									<Button
										color="danger"
										size="sm"
										disabled={deleting[region.id]}
										onclick={() => removeLogo(region.id)}
									>
										{#if deleting[region.id]}
											<Spinner size="sm" class="me-1" />
										{:else}
											<Icon name="trash" class="me-1" />
										{/if}
										{$_('regionen.logo_delete')}
									</Button>
								{/if}
							</div>
							<div class="text-muted" style="font-size: 0.7rem; margin-top: 0.25rem;">
								{$_('regionen.logo_hint')}
							</div>
						</div>
					</div>
				</div>
			{/each}
		</div>
	{/if}
</Container>

{#snippet regionFormBody()}
	<FormGroup class="mb-3">
		<Label for="region-name">{$_('regionen.name')}</Label>
		<Input id="region-name" bind:value={formName} maxlength={200} required />
	</FormGroup>
	<FormGroup class="mb-3">
		<Label for="region-kuerzel">{$_('regionen.kuerzel')}</Label>
		<Input id="region-kuerzel" bind:value={formKuerzel} maxlength={10} required />
	</FormGroup>
	<FormGroup class="mb-3">
		<Label for="region-typ">{$_('regionen.typ')}</Label>
		<Input id="region-typ" bind:value={formTyp} list="region-typ-options" maxlength={50} required />
		<datalist id="region-typ-options">
			{#each regionTypOptions as typ (typ)}
				<option value={typ}></option>
			{/each}
		</datalist>
	</FormGroup>
	<FormGroup>
		<Label for="region-uebergeordnet">{$_('regionen.uebergeordnet')}</Label>
		<Input id="region-uebergeordnet" type="select" bind:value={formUebergeordnet}>
			<option value={null}>{$_('regionen.uebergeordnet_none')}</option>
			{#each parentOptions as r (r.id)}
				<option value={r.id}>{r.region_name}</option>
			{/each}
		</Input>
	</FormGroup>
{/snippet}

{#snippet regionFormFooter()}
	<Button
		color="success"
		onclick={saveRegion}
		disabled={saving || !formName.trim() || !formKuerzel.trim() || !formTyp.trim()}
	>
		{#if saving}
			<Spinner size="sm" class="me-2" />{$_('regionen.saving')}
		{:else}
			{$_('regionen.save')}
		{/if}
	</Button>
{/snippet}

<!-- Create Region Modal -->
<Modal
	isOpen={createRegionModalOpen}
	toggle={() => (createRegionModalOpen = !createRegionModalOpen)}
>
	<ModalHeader toggle={() => (createRegionModalOpen = false)}>
		{$_('regionen.create_region')}
	</ModalHeader>
	<ModalBody>
		{@render regionFormBody()}
	</ModalBody>
	<ModalFooter>
		{@render regionFormFooter()}
		<Button color="secondary" onclick={() => (createRegionModalOpen = false)}
			>{$_('regionen.cancel')}</Button
		>
	</ModalFooter>
</Modal>

<!-- Edit Region Modal -->
<Modal isOpen={editRegionModalOpen} toggle={() => (editRegionModalOpen = !editRegionModalOpen)}>
	<ModalHeader toggle={() => (editRegionModalOpen = false)}>
		{$_('regionen.edit_region')}
	</ModalHeader>
	<ModalBody>
		{@render regionFormBody()}
	</ModalBody>
	<ModalFooter>
		{@render regionFormFooter()}
		<Button color="secondary" onclick={() => (editRegionModalOpen = false)}
			>{$_('regionen.cancel')}</Button
		>
	</ModalFooter>
</Modal>

<!-- Delete Region Confirm Modal -->
<ConfirmModal
	open={deleteRegionOpen}
	title={$_('regionen.delete_confirm_title')}
	message={$_('regionen.delete_confirm_text', {
		values: { name: deleteRegionTarget?.region_name ?? '' }
	})}
	confirmLabel={$_('regionen.delete')}
	loading={deletingRegion}
	onConfirm={executeDeleteRegion}
	onCancel={() => (deleteRegionOpen = false)}
/>

<style>
	.region-logo {
		width: 56px;
		height: 56px;
		object-fit: contain;
		flex-shrink: 0;
	}
	.region-logo-placeholder {
		width: 56px;
		height: 56px;
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
	}
	.region-name {
		word-break: break-word;
		overflow-wrap: break-word;
	}
</style>
