<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import { vereineApi, type Region } from '$lib/api/vereinsverwaltung';
	import { wettkampfApi, type Mannschaft } from '$lib/api/wettkampf';
	import { einstellungen } from '$lib/stores/einstellungen.svelte';
	import { APIError } from '$lib/api/client';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import {
		Container,
		Card,
		CardBody,
		CardHeader,
		Form,
		FormGroup,
		Label,
		Input,
		Button,
		Spinner,
		Alert,
		Icon
	} from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';

	const routeId = $derived($page.params.id);
	const isNew = $derived(routeId === 'neu');
	const vereinId = $derived(isNew ? null : Number(routeId));

	const canWrite = $derived(
		isNew
			? !!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.add_verein'))
			: !!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.change_verein'))
	);
	const canManageMannschaften = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.add_mannschaft'))
	);

	$effect(() => {
		if (auth.initialized && !canWrite) goto("/verwaltung/vereine");
	});

	// ── Stammdaten ────────────────────────────────────────────────────────────
	let name = $state('');
	let identifier = $state('');
	let regionId = $state<number | null>(null);
	let website = $state('');
	let description = $state('');

	let regionen = $state<Region[]>([]);
	let loading = $state(true);
	let saving = $state(false);
	let error = $state('');

	// ── Logo ─────────────────────────────────────────────────────────────────
	let logoUrl = $state<string | null>(null);
	let uploadingLogo = $state(false);
	let deletingLogo = $state(false);
	let logoError = $state('');
	let fileInput = $state<HTMLInputElement | null>(null);

	async function onLogoFileSelected(e: Event) {
		const file = (e.target as HTMLInputElement).files?.[0];
		if (!file || !vereinId) return;
		if (file.size > 2 * 1024 * 1024) {
			logoError = $_('vereine.logo_error_size');
			if (fileInput) fileInput.value = '';
			return;
		}
		uploadingLogo = true;
		logoError = '';
		try {
			const updated = await vereineApi.uploadLogo(auth.accessToken!, vereinId, file);
			logoUrl = updated.logo_url;
		} catch {
			logoError = $_('vereine.logo_error_upload');
		} finally {
			uploadingLogo = false;
			if (fileInput) fileInput.value = '';
		}
	}

	async function removeLogo() {
		if (!vereinId) return;
		deletingLogo = true;
		logoError = '';
		try {
			await vereineApi.deleteLogo(auth.accessToken!, vereinId);
			logoUrl = null;
		} catch {
			logoError = $_('vereine.logo_error_delete');
		} finally {
			deletingLogo = false;
		}
	}

	// ── Mannschaften ──────────────────────────────────────────────────────────
	// Startet mit dem aktuellen Sportjahr aus den zentralen Einstellungen
	let mannschaftJahr = $state(einstellungen.aktuellesSportjahr);
	let mannschaften = $state<Mannschaft[]>([]);
	let mannschaftenLoading = $state(false);
	let mannschaftenError = $state('');
	let creatingMannschaft = $state(false);
	let deleteMannschaftTarget = $state<Mannschaft | null>(null);
	let deletingMannschaft = $state(false);

	onMount(async () => {
		if (!auth.initialized) return;
		await loadData();
	});

	$effect(() => {
		if (auth.initialized && canWrite && loading) {
			loadData();
		}
	});

	async function loadData() {
		loading = true;
		error = '';
		try {
			regionen = await vereineApi.listRegionen(auth.accessToken!);
			if (!isNew) {
				const v = await vereineApi.getVerein(auth.accessToken!, Number(routeId));
				name = v.name;
				identifier = v.identifier;
				regionId = v.region_id;
				website = v.website;
				description = v.description;
				logoUrl = v.logo_url;
			} else {
				regionId = regionen[0]?.id ?? null;
			}
		} catch {
			error = $_('vereine.error_load');
		} finally {
			loading = false;
		}
	}

	async function save() {
		if (!regionId) return;
		saving = true;
		error = '';
		try {
			const data = { name, identifier, region_id: regionId, website, description };
			if (isNew) {
				await vereineApi.createVerein(auth.accessToken!, data);
			} else {
				await vereineApi.updateVerein(auth.accessToken!, Number(routeId), data);
			}
			goto("/verwaltung/vereine");
		} catch (e) {
			if (e instanceof APIError && e.status === 409) {
				error = $_('vereine.error_duplicate');
			} else {
				error = $_('vereine.error_save');
			}
		} finally {
			saving = false;
		}
	}

	// ── Mannschaften-Funktionen ───────────────────────────────────────────────

	async function loadMannschaften() {
		if (!vereinId) return;
		mannschaftenLoading = true;
		mannschaftenError = '';
		try {
			mannschaften = await wettkampfApi.listMannschaften(auth.accessToken!, {
				verein_id: vereinId,
				sportjahr: mannschaftJahr
			});
		} catch {
			mannschaftenError = $_('mannschaften.error_load');
		} finally {
			mannschaftenLoading = false;
		}
	}

	async function createMannschaft() {
		if (!vereinId) return;
		creatingMannschaft = true;
		mannschaftenError = '';
		try {
			const m = await wettkampfApi.createMannschaft(auth.accessToken!, {
				verein_id: vereinId,
				// Immer das zentral gesetzte Sportjahr verwenden — nicht das Ansicht-Jahr
				sportjahr: einstellungen.aktuellesSportjahr
			});
			// Neue Mannschaft direkt anhängen, Liste neu laden für korrekte Nummerierung
			mannschaften = [...mannschaften, m];
			await loadMannschaften();
		} catch {
			mannschaftenError = $_('mannschaften.error_save');
		} finally {
			creatingMannschaft = false;
		}
	}

	async function confirmDeleteMannschaft() {
		if (!deleteMannschaftTarget) return;
		deletingMannschaft = true;
		mannschaftenError = '';
		try {
			await wettkampfApi.deleteMannschaft(auth.accessToken!, deleteMannschaftTarget.id);
			deleteMannschaftTarget = null;
			// Nummerierung neu laden, da Backend nach Löschen renummeriert
			await loadMannschaften();
		} catch {
			mannschaftenError = $_('mannschaften.error_delete');
			deleteMannschaftTarget = null;
		} finally {
			deletingMannschaft = false;
		}
	}

	// Sobald der Einstellungen-Store geladen ist, Standard-Jahr anpassen (falls noch kein Jahreswechsel)
	$effect(() => {
		if (einstellungen.loaded) mannschaftJahr = einstellungen.aktuellesSportjahr;
	});

	// Lädt Mannschaften wenn Verein-Seite geladen ist und Jahr sich ändert
	$effect(() => {
		if (!isNew && auth.initialized) loadMannschaften();
	});

	// Neu laden bei Jahreswechsel
	$effect(() => {
		mannschaftJahr; // tracked dependency
		if (!isNew && auth.initialized && !loading) loadMannschaften();
	});
</script>

<Container class="py-4" style="max-width:680px">
	<Breadcrumb items={[
		{ label: $_('verwaltung.title'), href: '/verwaltung' },
		{ label: $_('vereine.title'), href: '/verwaltung/vereine' },
		{ label: isNew ? $_('vereine.create_title') : (name || '…') }
	]} />

	<Card>
		<CardHeader>
			<h5 class="mb-0">
				{isNew ? $_('vereine.create_title') : $_('vereine.edit_title')}
			</h5>
		</CardHeader>
		<CardBody>
			{#if error}
				<Alert color="danger" dismissible>{error}</Alert>
			{/if}

			{#if loading}
				<div class="text-center py-4">
					<Spinner />
				</div>
			{:else}
				<Form onsubmit={(e) => { e.preventDefault(); save(); }}>
					<FormGroup>
						<Label for="name">{$_('vereine.name')} *</Label>
						<Input
							id="name"
							type="text"
							bind:value={name}
							placeholder={$_('vereine.name_placeholder')}
							required
							pattern="(?=.*[A-Za-zäÄüÜöÖß])[A-Za-zäÄüÜöÖß0-9 \-\.]{'{1,50}'}"
							maxlength={50}
						/>
					</FormGroup>

					<FormGroup>
						<Label for="identifier">{$_('vereine.identifier')} *</Label>
						<Input
							id="identifier"
							type="text"
							bind:value={identifier}
							placeholder={$_('vereine.identifier_placeholder')}
							required
							pattern="(?=.*[0-9])[A-Z0-9]{'{8,20}'}"
							maxlength={20}
							style="font-family: monospace"
						/>
						<div class="form-text text-muted">8–20 Zeichen, nur Großbuchstaben und Ziffern, mind. eine Ziffer</div>
					</FormGroup>

					<FormGroup>
						<Label for="region">{$_('vereine.region')} *</Label>
						<Input
							id="region"
							type="select"
							bind:value={regionId}
							required
						>
							{#each regionen as r (r.id)}
								<option value={r.id}>{r.region_name}</option>
							{/each}
						</Input>
					</FormGroup>

					<FormGroup>
						<Label for="website">{$_('vereine.website')}</Label>
						<Input
							id="website"
							type="url"
							bind:value={website}
							placeholder={$_('vereine.website_placeholder')}
						/>
					</FormGroup>

					<FormGroup>
						<Label for="description">{$_('vereine.description')}</Label>
						<Input
							id="description"
							type="textarea"
							bind:value={description}
							placeholder={$_('vereine.description_placeholder')}
							maxlength={300}
							rows={3}
						/>
						<div class="form-text text-muted text-end">{description.length}/300</div>
					</FormGroup>

					<div class="d-flex gap-2 mt-3">
						<Button type="submit" color="success" disabled={saving || !name || !identifier || !regionId}>
							{#if saving}
								<Spinner size="sm" class="me-1" />{$_('vereine.saving')}
							{:else}
								<Icon name="check-lg" class="me-1" />{$_('vereine.save')}
							{/if}
						</Button>
						<Button color="outline-secondary" href="/verwaltung/vereine">
							{$_('vereine.cancel')}
						</Button>
					</div>
				</Form>
			{/if}
		</CardBody>
	</Card>

<!-- ── Logo (nur bei bestehendem Verein) ─────────────────────────────────── -->
{#if !isNew}
	<Card class="mt-4">
		<CardHeader class="fw-semibold">
			<Icon name="image" class="me-1" />{$_('vereine.logo_title')}
		</CardHeader>
		<CardBody>
			{#if logoError}
				<Alert color="danger" class="mb-3">{logoError}</Alert>
			{/if}
			<div class="d-flex align-items-center gap-4 flex-wrap">
				<!-- Vorschau -->
				<div class="logo-preview border rounded d-flex align-items-center justify-content-center bg-light">
					{#if logoUrl}
						<img src={logoUrl} alt={name} class="logo-img" />
					{:else}
						<Icon name="shield" class="text-secondary" style="font-size: 3rem;" />
					{/if}
				</div>

				<!-- Aktionen -->
				<div class="d-flex flex-column gap-2">
					<input
						bind:this={fileInput}
						type="file"
						accept="image/jpeg,image/png,image/webp,image/svg+xml,image/gif"
						class="d-none"
						onchange={onLogoFileSelected}
					/>
					<Button
						color="success"
						size="sm"
						disabled={uploadingLogo}
						onclick={() => fileInput?.click()}
					>
						{#if uploadingLogo}
							<Spinner size="sm" class="me-1" />
						{:else}
							<Icon name="upload" class="me-1" />
						{/if}
						{$_('vereine.logo_upload')}
					</Button>
					{#if logoUrl}
						<Button
							color="outline-danger"
							size="sm"
							disabled={deletingLogo}
							onclick={removeLogo}
						>
							{#if deletingLogo}
								<Spinner size="sm" class="me-1" />
							{:else}
								<Icon name="trash" class="me-1" />
							{/if}
							{$_('vereine.logo_delete')}
						</Button>
					{/if}
					<p class="text-muted small mb-0">{$_('vereine.logo_hint')}</p>
				</div>
			</div>
		</CardBody>
	</Card>
{/if}

<!-- ── Mannschaften (nur bei bestehendem Verein) ─────────────────────────── -->
{#if !isNew}
	<Card class="mt-4">
		<CardHeader class="d-flex justify-content-between align-items-center flex-wrap gap-2">
			<span class="fw-semibold"><Icon name="people-fill" class="me-1" />{$_('mannschaften.title')}</span>
			<div class="d-flex align-items-center gap-2">
				<!-- Sportjahr-Wechsler: bestimmt welche Mannschaften angezeigt werden -->
				<select class="form-select form-select-sm" style="width:auto" bind:value={mannschaftJahr}>
					{#each Array.from({ length: 5 }, (_, i) => einstellungen.aktuellesSportjahr - i) as y (y)}
						<option value={y}>{y}</option>
					{/each}
				</select>
				{#if canManageMannschaften}
					<Button color="success" size="sm" onclick={createMannschaft} disabled={creatingMannschaft}>
						{#if creatingMannschaft}<Spinner size="sm" class="me-1" />{:else}<Icon name="plus-lg" class="me-1" />{/if}
						{$_('mannschaften.new')}
					</Button>
				{/if}
			</div>
		</CardHeader>
		<CardBody class="p-0">
			{#if mannschaftenError}
				<Alert color="danger" class="m-3 mb-0">{mannschaftenError}</Alert>
			{/if}
			{#if mannschaftenLoading}
				<div class="text-center py-4"><Spinner /></div>
			{:else if mannschaften.length === 0}
				<p class="text-muted text-center py-4 mb-0">{$_('mannschaften.keine')}</p>
			{:else}
				<div class="table-responsive">
					<table class="table table-striped table-hover align-middle mb-0">
						<thead class="table-light">
							<tr>
								<th style="width:60px">{$_('mannschaften.nummer')}</th>
								<th>{$_('mannschaften.veranstaltung')}</th>
								<th>{$_('mannschaften.mitglieder')}</th>
								<th class="text-end">{$_('mitglieder.actions')}</th>
							</tr>
						</thead>
						<tbody>
							{#each mannschaften as m (m.id)}
								<tr>
									<!-- Nummer ist liga-hierarchisch berechnet (höchste Liga = 1) -->
									<td class="fw-semibold">{m.nummer}</td>
									<td>
										{#if m.veranstaltung_name}
											<span class="badge bg-primary-subtle text-primary-emphasis">{m.liga_name}</span>
											<span class="ms-1 small text-muted">{m.veranstaltung_name}</span>
										{:else}
											<span class="badge bg-secondary-subtle text-secondary-emphasis">{$_('mannschaften.pool')}</span>
										{/if}
									</td>
									<td>{m.mitglieder_count}</td>
									<td class="text-end">
										<Button color="outline-primary" size="sm" href="/verwaltung/mannschaften/{m.id}" class="me-1">
											<Icon name="people" />
										</Button>
										{#if canManageMannschaften}
											<Button
												color="outline-danger"
												size="sm"
												onclick={() => (deleteMannschaftTarget = m)}
											>
												<Icon name="trash" />
											</Button>
										{/if}
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{/if}
		</CardBody>
	</Card>
{/if}
</Container>

<ConfirmModal
	open={deleteMannschaftTarget !== null}
	title={$_('mannschaften.confirm_delete_title')}
	message={$_('mannschaften.confirm_delete', { values: { nummer: deleteMannschaftTarget?.nummer ?? '' } })}
	loading={deletingMannschaft}
	onConfirm={confirmDeleteMannschaft}
	onCancel={() => (deleteMannschaftTarget = null)}
/>

<style>
	.logo-preview {
		width: 100px;
		height: 100px;
		flex-shrink: 0;
	}
	.logo-img {
		max-width: 92px;
		max-height: 92px;
		object-fit: contain;
	}
</style>
