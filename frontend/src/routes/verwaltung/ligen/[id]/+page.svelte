<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import { wettkampfApi, type Liga, type LigaDatei } from '$lib/api/wettkampf';
	import { vereineApi, type Region } from '$lib/api/vereinsverwaltung';
	import { adminApi, type AdminUser } from '$lib/api/admin';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
		Container,
		Button,
		Spinner,
		Form,
		FormGroup,
		Label,
		Icon
	} from '@sveltestrap/sveltestrap';
	import FormField from '$lib/components/FormField.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import FormFooter from '$lib/components/FormFooter.svelte';
	import RichTextEditor from '$lib/components/RichTextEditor.svelte';

	const isNew = $derived($page.params.id === 'neu');
	const ligaId = $derived(isNew ? null : Number($page.params.id));

	const canEdit = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission(isNew ? 'wettkampf.add_liga' : 'wettkampf.change_liga')
		)
	);

	$effect(() => {
		if (auth.initialized && !canEdit) goto('/verwaltung/ligen');
	});

	// form state
	let name = $state('');
	let regionId = $state<number | null>(null);
	let disziplinId = $state<number | null>(null);
	let uebergeordneteLigaId = $state<number | null>(null);
	let uebergeordneteLigaName = $state<string | null>(null);
	let verantwortlicherId = $state<number | null>(null);
	// Roher Wert direkt von der API — anders als verantwortlicherId (das für Nicht-Staff
	// unten immer auf "sich selbst" überschrieben wird, s. loadAll) wird dieser Wert für
	// die Co-Ligaleiter-Berechtigungsprüfung gebraucht und darf nicht verfälscht sein.
	let ligaVerantwortlicherIdRaw = $state<number | null>(null);
	let coVerantwortlicheIds = $state<number[]>([]);
	let coVerantwortlicheOriginal = $state<{ id: number; email: string }[]>([]);
	let beschreibung = $state('');
	let modus = $state(1);
	let hatVeranstaltungen = $state(false);

	// reference data
	let regionen = $state<Region[]>([]);
	let disziplinen = $state<{ id: number; name: string }[]>([]);
	let alleligen = $state<Liga[]>([]);
	let users = $state<AdminUser[]>([]);

	let loading = $state(true);
	let saving = $state(false);

	// ── Dateien ───────────────────────────────────────────────────────────────
	let dateien = $state<LigaDatei[]>([]);
	let dateiFileInput = $state<HTMLInputElement | null>(null);
	let dateiName = $state('');
	let uploadingDatei = $state(false);
	let deletingDateiId = $state<number | null>(null);

	async function onDateiFileSelected(e: Event) {
		const file = (e.target as HTMLInputElement).files?.[0];
		if (!file || !ligaId) return;
		if (file.size > 10 * 1024 * 1024) {
			toasts.error($_('ligen.datei_error_size'));
			if (dateiFileInput) dateiFileInput.value = '';
			return;
		}
		const name = dateiName.trim() || file.name;
		uploadingDatei = true;
		try {
			const d = await wettkampfApi.uploadLigaDatei(auth.accessToken!, ligaId, name, file);
			dateien = [...dateien, d];
			dateiName = '';
		} catch (e) {
			toastFromError(e);
		} finally {
			uploadingDatei = false;
			if (dateiFileInput) dateiFileInput.value = '';
		}
	}

	async function removeDatei(dateiId: number) {
		if (!ligaId) return;
		deletingDateiId = dateiId;
		try {
			await wettkampfApi.deleteLigaDatei(auth.accessToken!, ligaId, dateiId);
			dateien = dateien.filter((d) => d.id !== dateiId);
		} catch (e) {
			toastFromError(e);
		} finally {
			deletingDateiId = null;
		}
	}

	// ── Logo ─────────────────────────────────────────────────────────────────
	let logoUrl = $state<string | null>(null);
	let uploadingLogo = $state(false);
	let deletingLogo = $state(false);
	let fileInput = $state<HTMLInputElement | null>(null);

	async function onLogoFileSelected(e: Event) {
		const file = (e.target as HTMLInputElement).files?.[0];
		if (!file || !ligaId) return;
		if (file.size > 2 * 1024 * 1024) {
			toasts.error($_('ligen.logo_error_size'));
			if (fileInput) fileInput.value = '';
			return;
		}
		uploadingLogo = true;
		try {
			const updated = await wettkampfApi.uploadLigaLogo(auth.accessToken!, ligaId, file);
			logoUrl = updated.logo_url;
		} catch (e) {
			toastFromError(e);
		} finally {
			uploadingLogo = false;
			if (fileInput) fileInput.value = '';
		}
	}

	async function removeLogo() {
		if (!ligaId) return;
		deletingLogo = true;
		try {
			await wettkampfApi.deleteLigaLogo(auth.accessToken!, ligaId);
			logoUrl = null;
		} catch (e) {
			toastFromError(e);
		} finally {
			deletingLogo = false;
		}
	}

	// Bug #133: Ligaleiter (nicht Staff) müssen eine übergeordnete Liga angeben.
	// Pflicht nur beim Anlegen bzw. wenn die bestehende Liga bereits eine Elternliga hat;
	// bestehende Wurzel-Ligen bleiben ohne Änderung speicherbar.
	let hatteUebergeordnete = $state(false);
	const uebergeordnetePflicht = $derived(!auth.user?.is_staff && (isNew || hatteUebergeordnete));
	const canSave = $derived(
		!!(name && regionId && disziplinId && (!uebergeordnetePflicht || uebergeordneteLigaId))
	);

	// Self-Service-Regel aus #7: primärer Ligaleiter, bestehende Co-Ligaleiter dieser Liga
	// und Admins dürfen das Co-Ligaleiter-Feld bearbeiten. Nur bei bestehender Liga relevant
	// (Backend-Create unterstützt co_verantwortliche_ids nicht, s. #7).
	const canEditCoVerantwortliche = $derived(
		!isNew &&
			!!(
				auth.user?.is_staff ||
				ligaVerantwortlicherIdRaw === auth.user?.id ||
				coVerantwortlicheOriginal.some((u) => u.id === auth.user?.id)
			)
	);

	function toggleCoVerantwortlicher(id: number) {
		coVerantwortlicheIds = coVerantwortlicheIds.includes(id)
			? coVerantwortlicheIds.filter((x) => x !== id)
			: [...coVerantwortlicheIds, id];
	}

	onMount(async () => {
		if (!auth.initialized) return;
		await loadAll();
	});

	$effect(() => {
		if (auth.initialized && canEdit) loadAll();
	});

	async function loadAll() {
		loading = true;
		try {
			// Ligaleiter darf nur sich selbst als Verantwortlichen eintragen (Issue #115) —
			// für sie wird die Auswahlliste erst gar nicht geladen, der bestehende
			// Fallback-Zweig (deaktiviertes Feld mit eigenem Usernamen) greift dann automatisch.
			const [r, d, l, ligaleiterUsers, adminUsers] = await Promise.all([
				vereineApi.listRegionen(auth.accessToken!),
				wettkampfApi.listDisziplinen(auth.accessToken!),
				wettkampfApi.listLigen(auth.accessToken!),
				auth.user?.is_staff
					? adminApi
							.listUsersByGroup(auth.accessToken!, 'Ligaleiter')
							.catch(() => [] as AdminUser[])
					: Promise.resolve([] as AdminUser[]),
				auth.user?.is_staff
					? adminApi.listUsersByGroup(auth.accessToken!, 'Admin').catch(() => [] as AdminUser[])
					: Promise.resolve([] as AdminUser[])
			]);
			regionen = r;
			disziplinen = d;
			alleligen = isNew ? l : l.filter((x: Liga) => x.id !== ligaId);
			// Nur Ligaleiter und Admins sind als Verantwortliche wählbar
			const seenIds = new Set<number>();
			users = [...ligaleiterUsers, ...adminUsers].filter((u) => {
				if (seenIds.has(u.id)) return false;
				seenIds.add(u.id);
				return true;
			});

			if (!isNew && ligaId) {
				const liga = await wettkampfApi.getLiga(auth.accessToken!, ligaId);
				name = liga.name;
				regionId = liga.region_id;
				disziplinId = liga.disziplin_id;
				uebergeordneteLigaId = liga.uebergeordnete_liga_id;
				uebergeordneteLigaName = liga.uebergeordnete_liga_name;
				hatteUebergeordnete = liga.uebergeordnete_liga_id !== null;
				verantwortlicherId = auth.user?.is_staff
					? liga.verantwortlicher_id
					: (auth.user?.id ?? null);
				ligaVerantwortlicherIdRaw = liga.verantwortlicher_id;
				coVerantwortlicheOriginal = liga.co_verantwortliche ?? [];
				coVerantwortlicheIds = coVerantwortlicheOriginal.map((u) => u.id);
				beschreibung = liga.beschreibung;
				modus = liga.modus;
				hatVeranstaltungen = liga.hat_veranstaltungen;
				logoUrl = liga.logo_url;
				dateien = liga.dateien ?? [];
			} else {
				// Beim Erstellen: aktuellen User als Verantwortlichen vorauswählen
				verantwortlicherId = auth.user?.id ?? null;
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	async function save(e: Event) {
		e.preventDefault();
		if (!canSave) return;
		saving = true;
		try {
			const payload = {
				name,
				region_id: regionId!,
				disziplin_id: disziplinId!,
				uebergeordnete_liga_id: uebergeordneteLigaId,
				// Bestehende Liga: Hauptverantwortlichen unverändert lassen (ein Co-Ligaleiter darf ihn nicht
				// verdrängen); nur beim Anlegen trägt sich ein Ligaleiter selbst ein.
				verantwortlicher_id:
					isNew || auth.user?.is_staff ? verantwortlicherId : ligaVerantwortlicherIdRaw,
				beschreibung,
				modus
			};
			if (isNew) {
				await wettkampfApi.createLiga(auth.accessToken!, payload);
			} else {
				await wettkampfApi.updateLiga(auth.accessToken!, ligaId!, {
					...payload,
					// Nur mitschicken, wenn tatsächlich editierbar — sonst würde ein leeres/
					// veraltetes lokales Array fremde Co-Ligaleiter-Zuordnungen überschreiben.
					...(canEditCoVerantwortliche ? { co_verantwortliche_ids: coVerantwortlicheIds } : {})
				});
			}
			goto('/verwaltung/ligen');
		} catch (e) {
			toastFromError(e);
		} finally {
			saving = false;
		}
	}
</script>

<Container class="py-4" xl>
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('ligen.title'), href: '/verwaltung/ligen' },
			{ label: isNew ? $_('ligen.create_title') : name || '…' }
		]}
	/>
	<h1 class="h4 mb-4">{isNew ? $_('ligen.create_title') : $_('ligen.edit_title')}</h1>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<Form onsubmit={save}>
			<FormField
				id="name"
				label={$_('ligen.name')}
				bind:value={name}
				placeholder={$_('ligen.name_placeholder')}
				required
				icon="trophy"
			/>

			<FormGroup class="mb-3">
				<Label for="region">{$_('ligen.region')}</Label>
				<select id="region" class="form-select" bind:value={regionId} required>
					<option value={null} disabled>— {$_('ligen.region')} wählen —</option>
					{#each regionen as r (r.id)}
						<option value={r.id}>{r.region_name}</option>
					{/each}
				</select>
			</FormGroup>

			<FormGroup class="mb-3">
				<Label for="disziplin">{$_('ligen.disziplin')}</Label>
				<select id="disziplin" class="form-select" bind:value={disziplinId} required>
					<option value={null} disabled>— {$_('ligen.disziplin')} wählen —</option>
					{#each disziplinen as d (d.id)}
						<option value={d.id}>{d.name}</option>
					{/each}
				</select>
			</FormGroup>

			<FormGroup class="mb-3">
				<Label for="modus">{$_('ligen.modus')}</Label>
				<select id="modus" class="form-select" bind:value={modus} disabled={hatVeranstaltungen}>
					<option value={1}>{$_('ligen.modus_satzsystem')}</option>
					<option value={2}>{$_('ligen.modus_kosystem')}</option>
				</select>
				{#if hatVeranstaltungen}
					<div class="form-text">{$_('ligen.modus_locked_hint')}</div>
				{/if}
			</FormGroup>

			<FormGroup class="mb-3">
				<Label for="uebergeordnete">{$_('ligen.uebergeordnete_liga')}</Label>
				<select
					id="uebergeordnete"
					class="form-select"
					bind:value={uebergeordneteLigaId}
					required={uebergeordnetePflicht}
				>
					{#if uebergeordnetePflicht}
						<option value={null} disabled>{$_('ligen.uebergeordnete_liga_waehlen')}</option>
					{:else}
						<option value={null}>{$_('ligen.uebergeordnete_liga_none')}</option>
					{/if}
					{#if uebergeordneteLigaId && uebergeordneteLigaName && !alleligen.some((x) => x.id === uebergeordneteLigaId)}
						<option value={uebergeordneteLigaId}>{uebergeordneteLigaName}</option>
					{/if}
					{#each alleligen as l (l.id)}
						<option value={l.id}>{l.name}</option>
					{/each}
				</select>
			</FormGroup>

			<FormGroup class="mb-3">
				<Label for="verantwortlicher">{$_('ligen.verantwortlicher')}</Label>
				{#if users.length > 0}
					<select id="verantwortlicher" class="form-select" bind:value={verantwortlicherId}>
						<option value={null}>{$_('ligen.verantwortlicher_none')}</option>
						{#each users as u (u.id)}
							<option value={u.id}>{u.username} ({u.email})</option>
						{/each}
					</select>
				{:else}
					<input class="form-control" value={auth.user?.username ?? '—'} disabled />
				{/if}
			</FormGroup>

			{#if !isNew}
				<FormGroup class="mb-3">
					<Label for="co-verantwortliche-select">{$_('ligen.co_verantwortliche')}</Label>
					{#if users.length > 0 && canEditCoVerantwortliche}
						{#if coVerantwortlicheIds.length > 0}
							<div class="d-flex flex-wrap gap-2 mb-2">
								{#each coVerantwortlicheIds as id (id)}
									{@const u = users.find((x) => x.id === id)}
									{#if u}
										<span
											class="badge rounded-pill bg-primary-subtle text-primary-emphasis d-inline-flex align-items-center gap-2 py-2 px-3 fw-normal"
										>
											{u.username} ({u.email})
											<button
												type="button"
												class="btn-close btn-close-sm"
												aria-label={$_('ligen.co_verantwortliche_remove')}
												onclick={() => toggleCoVerantwortlicher(id)}
											></button>
										</span>
									{/if}
								{/each}
							</div>
						{/if}
						<select
							id="co-verantwortliche-select"
							class="form-select"
							value=""
							onchange={(e) => {
								const id = Number((e.target as HTMLSelectElement).value);
								if (id) toggleCoVerantwortlicher(id);
								(e.target as HTMLSelectElement).value = '';
							}}
						>
							<option value="">{$_('ligen.co_verantwortliche_add')}</option>
							{#each users.filter((u) => !coVerantwortlicheIds.includes(u.id)) as u (u.id)}
								<option value={u.id}>{u.username} ({u.email})</option>
							{/each}
						</select>
						<div class="form-text">{$_('ligen.co_verantwortliche_hint')}</div>
					{:else if coVerantwortlicheOriginal.length > 0}
						<div class="text-muted small">
							{coVerantwortlicheOriginal.map((u) => u.email).join(', ')}
						</div>
						<div class="form-text">{$_('ligen.co_verantwortliche_hint_readonly')}</div>
					{:else}
						<div class="text-muted small">{$_('ligen.co_verantwortliche_none')}</div>
						<div class="form-text">{$_('ligen.co_verantwortliche_hint_readonly')}</div>
					{/if}
				</FormGroup>
			{/if}

			<FormGroup class="mb-4">
				<Label for="beschreibung">{$_('ligen.beschreibung')}</Label>
				<RichTextEditor bind:value={beschreibung} />
			</FormGroup>

			<FormFooter
				{saving}
				disabled={!canSave}
				cancelHref="/verwaltung/ligen"
				saveLabel={$_('vereine.save')}
				cancelLabel={$_('vereine.cancel')}
			/>
		</Form>

		{#if !isNew && ligaId}
			<!-- ── Logo ──────────────────────────────────────────────────── -->
			<div class="card border-0 shadow-sm mt-4">
				<div class="card-header bg-transparent fw-semibold">
					<Icon name="image" class="me-1" />{$_('ligen.logo_title')}
				</div>
				<div class="card-body">
					<div class="d-flex align-items-center gap-4 flex-wrap">
						{#if logoUrl}
							<img
								src={logoUrl}
								alt={name}
								class="logo-surface"
								style="width:100px;height:100px;object-fit:contain;"
							/>
						{:else}
							<div
								class="text-muted"
								style="width:100px;height:100px;display:flex;align-items:center;justify-content:center;border:2px dashed var(--bs-border-color);border-radius:8px;"
							>
								<Icon name="trophy" style="font-size:2.5rem;" />
							</div>
						{/if}
						<div>
							<p class="text-muted small mb-2">{$_('ligen.logo_hint')}</p>
							<div class="d-flex gap-2 flex-wrap">
								<label class="btn btn-success btn-sm mb-0" class:disabled={uploadingLogo}>
									{#if uploadingLogo}
										<Spinner size="sm" class="me-1" />
									{:else}
										<Icon name="upload" class="me-1" />
									{/if}
									{$_('ligen.logo_upload')}
									<input
										type="file"
										accept="image/jpeg,image/png,image/webp,image/svg+xml,image/gif"
										class="d-none"
										bind:this={fileInput}
										onchange={onLogoFileSelected}
									/>
								</label>
								{#if logoUrl}
									<Button color="danger" size="sm" disabled={deletingLogo} onclick={removeLogo}>
										{#if deletingLogo}
											<Spinner size="sm" class="me-1" />
										{:else}
											<Icon name="trash" class="me-1" />
										{/if}
										{$_('ligen.logo_delete')}
									</Button>
								{/if}
							</div>
						</div>
					</div>
				</div>
			</div>

			<!-- ── Dateien ───────────────────────────────────────────────── -->
			<div class="card border-0 shadow-sm mt-4">
				<div class="card-header bg-transparent fw-semibold">
					<Icon name="paperclip" class="me-1" />{$_('ligen.dateien_title')}
				</div>
				<div class="card-body">
					{#if dateien.length > 0}
						<ul class="list-group list-group-flush mb-3">
							{#each dateien as d (d.id)}
								<li class="list-group-item d-flex align-items-center gap-2 px-0">
									<Icon
										name={d.is_pdf ? 'file-earmark-pdf' : 'file-earmark-image'}
										class="text-muted flex-shrink-0"
									/>
									<a
										href={`/api/ligen/${ligaId}/dateien/${d.id}/download`}
										class="flex-grow-1 text-truncate">{d.name}</a
									>
									<Button
										id="delete-datei-{d.id}"
										color="danger"
										size="sm"
										disabled={deletingDateiId === d.id}
										onclick={() => removeDatei(d.id)}
										title={$_('ligen.datei_delete_title')}
									>
										{#if deletingDateiId === d.id}
											<Spinner size="sm" />
										{:else}
											<Icon name="trash" />
										{/if}
									</Button>
								</li>
							{/each}
						</ul>
					{:else}
						<p class="text-muted small mb-3">{$_('ligen.dateien_empty')}</p>
					{/if}

					<div class="d-flex gap-2 align-items-end flex-wrap">
						<div class="flex-grow-1" style="min-width:180px">
							<label class="form-label small mb-1">{$_('ligen.dateien_name_label')}</label>
							<input
								type="text"
								class="form-control form-control-sm"
								placeholder={$_('ligen.dateien_name_placeholder')}
								bind:value={dateiName}
							/>
						</div>
						<label class="btn btn-success btn-sm mb-0" class:disabled={uploadingDatei}>
							{#if uploadingDatei}
								<Spinner size="sm" class="me-1" />
							{:else}
								<Icon name="upload" class="me-1" />
							{/if}
							{$_('ligen.dateien_upload')}
							<input
								type="file"
								accept="application/pdf,image/jpeg,image/png,image/webp,image/gif"
								class="d-none"
								bind:this={dateiFileInput}
								onchange={onDateiFileSelected}
							/>
						</label>
					</div>
					<div class="text-muted small mt-1">{$_('ligen.dateien_hint')}</div>
				</div>
			</div>
		{/if}
	{/if}
</Container>
