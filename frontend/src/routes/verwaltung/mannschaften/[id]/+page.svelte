<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import {
		wettkampfApi,
		type Mannschaft,
		type Mannschaftsmitglied,
		type CreateMannschaftsmitgliedData
	} from '$lib/api/wettkampf';
	import { vereineApi, type Vereinsmitglied } from '$lib/api/vereinsverwaltung';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
		Container,
		Card,
		CardBody,
		CardHeader,
		Button,
		Collapse,
		Spinner,
		Alert,
		Icon,
		Badge,
		FormGroup,
		Label,
		Input
	} from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import RichTextEditor from '$lib/components/RichTextEditor.svelte';
	import AufstellungsVergleich from '$lib/components/AufstellungsVergleich.svelte';

	const mannschaftId = $derived(Number($page.params.id));

	const canEdit = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_mannschaft'))
	);

	$effect(() => {
		if (
			auth.initialized &&
			!auth.hasPermission('wettkampf.view_mannschaft') &&
			!auth.user?.is_staff
		) {
			goto('/verwaltung');
		}
	});

	// ── State ─────────────────────────────────────────────────────────────────
	let mannschaft = $state<Mannschaft | null>(null);

	// Issue #35 — zwei getrennte Sperr-Stufen statt einer pauschalen isLocked:
	// Bestehende Aufstellung (Entfernen) ist ab Laufend (2) gesperrt, Nachmeldung neuer
	// Mitglieder bleibt bis Abgeschlossen (3) möglich — analog zum Backend (add_mitglied
	// blockt erst bei Abgeschlossen, siehe FACHLICHKEIT.md „Veranstaltungs-Phase").
	const rosterLocked = $derived((mannschaft?.event_phase ?? 0) >= 2);
	const nachmeldungBlocked = $derived((mannschaft?.event_phase ?? 0) >= 3);
	let mitglieder = $state<Mannschaftsmitglied[]>([]);
	/** Alle Vereinsmitglieder des Vereins – für die Auswahl beim Hinzufügen */
	let vereinsmitglieder = $state<Vereinsmitglied[]>([]);
	let loading = $state(true);
	/** Aufstellung planen: standardmäßig eingeklappt */
	let lineupOpen = $state(false);

	// Mitglied-hinzufügen Form
	let selectedMitgliedId = $state<number | null>(null);
	let newRueckennummer = $state<number | null>(null);
	let addingMitglied = $state(false);

	let removeMitgliedTarget = $state<Mannschaftsmitglied | null>(null);
	let removingMitglied = $state(false);

	// ── Beschreibung ──────────────────────────────────────────────────────────
	let beschreibung = $state('');
	let savingBeschreibung = $state(false);

	// ── Foto ──────────────────────────────────────────────────────────────────
	let fotoUrl = $state<string | null>(null);
	let uploadingFoto = $state(false);
	let deletingFoto = $state(false);
	let fotoFileInput = $state<HTMLInputElement | null>(null);

	/** Nur Vereinsmitglieder anzeigen die noch nicht in der Mannschaft sind */
	const verfuegbareMitglieder = $derived(
		vereinsmitglieder.filter((vm) => !mitglieder.some((mm) => mm.member_id === vm.id))
	);

	/**
	 * Nächste freie Rückennummer: kleinste positive ganze Zahl, die noch nicht vergeben ist.
	 * Beispiel: belegt [1,3] → schlägt 2 vor; belegt [1,2,3] → schlägt 4 vor.
	 */
	const nextRueckennummer = $derived.by(() => {
		const taken = new Set(mitglieder.map((mm) => mm.back_number).filter((n) => n !== null));
		let n = 1;
		while (taken.has(n)) n++;
		return n;
	});

	// Rückennummer-Feld automatisch mit der nächsten freien Nummer vorausfüllen.
	// Reagiert auf mitglieder-Änderungen (nach Add/Remove), überschreibt aber keine
	// manuellen Eingaben, da newRueckennummer selbst keine Dependency ist.
	$effect(() => {
		newRueckennummer = nextRueckennummer;
	});

	onMount(async () => {
		if (!auth.initialized) return;
		await loadAll();
	});

	$effect(() => {
		if (auth.initialized) loadAll();
	});

	async function loadAll() {
		loading = true;
		try {
			const [m, mm] = await Promise.all([
				wettkampfApi.getMannschaft(auth.accessToken!, mannschaftId),
				wettkampfApi.listMitglieder(auth.accessToken!, mannschaftId)
			]);
			mannschaft = m;
			beschreibung = m.description;
			fotoUrl = m.photo_url;
			mitglieder = mm;

			// Vereinsmitglieder des Vereins laden für die Hinzufügen-Auswahl
			vereinsmitglieder = await vereineApi.listMitglieder(auth.accessToken!, m.club_id);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	async function addMitglied(e: Event) {
		e.preventDefault();
		if (!selectedMitgliedId) return;
		addingMitglied = true;
		try {
			const data: CreateMannschaftsmitgliedData = {
				member_id: selectedMitgliedId,
				back_number: newRueckennummer ?? undefined
			};
			const mm = await wettkampfApi.addMitglied(auth.accessToken!, mannschaftId, data);
			mitglieder = [...mitglieder, mm];
			selectedMitgliedId = null;
		} catch (e) {
			toastFromError(e);
		} finally {
			addingMitglied = false;
		}
	}

	async function confirmRemoveMitglied() {
		if (!removeMitgliedTarget) return;
		removingMitglied = true;
		try {
			await wettkampfApi.removeMitglied(auth.accessToken!, removeMitgliedTarget.id);
			mitglieder = mitglieder.filter((x) => x.id !== removeMitgliedTarget!.id);
			removeMitgliedTarget = null;
		} catch (e) {
			toastFromError(e);
			removeMitgliedTarget = null;
		} finally {
			removingMitglied = false;
		}
	}

	async function saveBeschreibung() {
		savingBeschreibung = true;
		try {
			const updated = await wettkampfApi.updateMannschaft(auth.accessToken!, mannschaftId, {
				description: beschreibung
			});
			mannschaft = updated;
			toasts.success($_('mannschaften.beschreibung_saved'));
		} catch (e) {
			toastFromError(e);
		} finally {
			savingBeschreibung = false;
		}
	}

	async function onFotoSelected(e: Event) {
		const file = (e.target as HTMLInputElement).files?.[0];
		if (!file) return;
		if (file.size > 2 * 1024 * 1024) {
			toasts.error($_('mannschaften.foto_error_size'));
			if (fotoFileInput) fotoFileInput.value = '';
			return;
		}
		uploadingFoto = true;
		try {
			const updated = await wettkampfApi.uploadFoto(auth.accessToken!, mannschaftId, file);
			fotoUrl = updated.photo_url;
			mannschaft = updated;
		} catch (e) {
			toastFromError(e);
		} finally {
			uploadingFoto = false;
			if (fotoFileInput) fotoFileInput.value = '';
		}
	}

	async function removeFoto() {
		deletingFoto = true;
		try {
			await wettkampfApi.deleteFoto(auth.accessToken!, mannschaftId);
			fotoUrl = null;
			if (mannschaft) mannschaft = { ...mannschaft, photo_url: null };
		} catch (e) {
			toastFromError(e);
		} finally {
			deletingFoto = false;
		}
	}
</script>

<Container class="py-4" style="max-width:720px">
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('vereine.title'), href: '/verwaltung/vereine' },
			...(mannschaft
				? [{ label: mannschaft.club_name, href: `/verwaltung/vereine/${mannschaft.club_id}` }]
				: []),
			{ label: mannschaft ? `${$_('mannschaften.titel_kurz')} ${mannschaft.number}` : '…' }
		]}
	/>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if mannschaft}
		<!-- ── Mannschaft-Info ──────────────────────────────────────────────── -->
		<Card class="mb-4 shadow-sm border-0">
			<CardHeader class="bg-transparent">
				<h5 class="mb-0">
					<Icon name="people-fill" class="me-2" />
					{$_('mannschaften.edit_title')}
				</h5>
			</CardHeader>
			<CardBody>
				<div class="row g-3">
					<div class="col-sm-6">
						<div class="text-muted small">{$_('vereine.name')}</div>
						<div class="fw-semibold">{mannschaft.club_name}</div>
					</div>
					<div class="col-sm-3">
						<!-- Nummer = Position in der Liga-Hierarchie des Vereins -->
						<div class="text-muted small">{$_('mannschaften.nummer')}</div>
						<div class="fw-semibold">{mannschaft.number}</div>
					</div>
					<div class="col-sm-3">
						<div class="text-muted small">{$_('mannschaften.sportjahr')}</div>
						<div class="fw-semibold">{mannschaft.sport_year}</div>
					</div>
					<div class="col-12">
						<div class="text-muted small">{$_('mannschaften.veranstaltung')}</div>
						{#if mannschaft.event_name}
							<Badge color="primary">{mannschaft.league_name}</Badge>
							<span class="ms-1">{mannschaft.event_name}</span>
						{:else}
							<Badge color="secondary">{$_('mannschaften.pool')}</Badge>
						{/if}
					</div>
				</div>
			</CardBody>
		</Card>

		<!-- ── Mitglieder ────────────────────────────────────────────────────── -->
		<Card class="shadow-sm border-0">
			<CardHeader class="bg-transparent fw-semibold">
				<Icon name="person-lines-fill" class="me-1" />{$_('mannschaften.mitglieder')}
				<span class="text-muted fw-normal ms-2 small">({mitglieder.length})</span>
			</CardHeader>
			<CardBody class="p-0">
				<!-- Hinweis: Abgeschlossen = komplett gesperrt, Laufend = Nachmeldung weiter möglich -->
				{#if nachmeldungBlocked}
					<Alert color="warning" class="m-3 mb-0">
						<Icon name="lock-fill" class="me-1" />
						Die Aufstellung ist gesperrt, da die Veranstaltung bereits läuft oder abgeschlossen ist.
					</Alert>
				{:else if rosterLocked}
					<Alert color="info" class="m-3 mb-0">
						<Icon name="info-circle" class="me-1" />
						{$_('mannschaften.nachmeldung_laufend_hinweis')}
					</Alert>
				{/if}

				<!-- Mitglied hinzufügen bis Phase Abgeschlossen möglich (Nachmeldung während Laufend) -->
				{#if canEdit && !nachmeldungBlocked}
					<div class="p-3 border-bottom bg-body-tertiary">
						<form onsubmit={addMitglied} class="row g-2 align-items-end">
							<div class="col-sm-7">
								<Label class="small">{$_('mannschaften.select_mitglied')}</Label>
								<select class="form-select form-select-sm" bind:value={selectedMitgliedId} required>
									<option value={null} disabled>— {$_('mannschaften.select_mitglied')} —</option>
									{#each verfuegbareMitglieder as vm (vm.id)}
										<option value={vm.id}>{vm.first_name} {vm.last_name}</option>
									{/each}
								</select>
							</div>
							<div class="col-sm-3">
								<Label class="small">{$_('mannschaften.rueckennummer')}</Label>
								<input
									type="number"
									class="form-control form-control-sm"
									bind:value={newRueckennummer}
									min={1}
									max={99}
								/>
							</div>
							<div class="col-sm-2">
								<Button
									id="add-mitglied-btn"
									type="submit"
									color="success"
									size="sm"
									disabled={addingMitglied || !selectedMitgliedId}
									class="w-100"
									title={$_('mannschaften.add_mitglied')}
								>
									{#if addingMitglied}<Spinner size="sm" />{:else}<Icon name="plus-lg" />{/if}
								</Button>
							</div>
						</form>
					</div>
				{/if}

				{#if mitglieder.length === 0}
					<p class="text-muted text-center py-4 mb-0">{$_('mannschaften.no_mitglieder')}</p>
				{:else}
					<div class="table-responsive">
						<table class="table table-striped table-hover align-middle mb-0">
							<thead class="table-light">
								<tr>
									<th style="width:80px">{$_('mannschaften.rueckennummer')}</th>
									<th>{$_('mannschaften.mitglied_name')}</th>
									{#if canEdit}<th class="text-end">{$_('mitglieder.actions')}</th>{/if}
								</tr>
							</thead>
							<tbody>
								{#each mitglieder as mm (mm.id)}
									<tr>
										<td class="fw-semibold">{mm.back_number ?? '—'}</td>
										<td>{mm.member_name}</td>
										{#if canEdit && !rosterLocked}
											<td class="text-end">
												<Button
													id="remove-mitglied-{mm.id}"
													color="outline-danger"
													size="sm"
													onclick={() => (removeMitgliedTarget = mm)}
													title={$_('mannschaften.remove_mitglied_title')}
												>
													<Icon name="trash" />
												</Button>
											</td>
										{/if}
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				{/if}
			</CardBody>
		</Card>

		{#if mitglieder.length >= 3}
			<Card class="mt-4 shadow-sm border-0">
				<CardHeader class="bg-transparent fw-semibold p-0">
					<button
						type="button"
						class="btn btn-link text-reset text-decoration-none fw-semibold w-100 text-start d-flex align-items-center px-3 py-2"
						aria-expanded={lineupOpen}
						aria-controls="lineup-collapse"
						onclick={() => (lineupOpen = !lineupOpen)}
					>
						<Icon name="bar-chart" class="me-2" />{$_('lineup.title')}
						<Icon name={lineupOpen ? 'chevron-up' : 'chevron-down'} class="ms-auto" />
					</button>
				</CardHeader>
				<Collapse isOpen={lineupOpen} id="lineup-collapse">
					<CardBody>
						<AufstellungsVergleich
							teamId={mannschaftId}
							eventId={mannschaft.event_id}
							members={mitglieder}
						/>
					</CardBody>
				</Collapse>
			</Card>
		{/if}

		{#if canEdit}
			<!-- ── Beschreibung ─────────────────────────────────────────────────── -->
			<Card class="mt-4 shadow-sm border-0">
				<CardHeader class="bg-transparent fw-semibold">
					<Icon name="text-left" class="me-1" />{$_('mannschaften.beschreibung')}
				</CardHeader>
				<CardBody>
					<div class="mb-3">
						<RichTextEditor bind:value={beschreibung} />
					</div>
					<Button color="primary" onclick={saveBeschreibung} disabled={savingBeschreibung}>
						{#if savingBeschreibung}
							<Spinner size="sm" class="me-1" />
							{$_('mannschaften.beschreibung_saving')}
						{:else}
							<Icon name="floppy" class="me-1" />
							{$_('mannschaften.beschreibung_save')}
						{/if}
					</Button>
				</CardBody>
			</Card>

			<!-- ── Foto ──────────────────────────────────────────────────────────── -->
			<Card class="mt-4 shadow-sm border-0">
				<CardHeader class="bg-transparent fw-semibold">
					<Icon name="image" class="me-1" />{$_('mannschaften.foto_title')}
				</CardHeader>
				<CardBody>
					<div class="d-flex align-items-center gap-4 flex-wrap">
						<div
							class="border rounded d-flex align-items-center justify-content-center bg-body-tertiary"
							style="width:120px;height:90px;overflow:hidden;"
						>
							{#if fotoUrl}
								<img src={fotoUrl} alt="" class="w-100 h-100" style="object-fit:cover;" />
							{:else}
								<Icon name="image" class="text-secondary" style="font-size:2.5rem;" />
							{/if}
						</div>
						<div class="d-flex flex-column gap-2">
							<input
								bind:this={fotoFileInput}
								type="file"
								accept="image/jpeg,image/png,image/webp"
								class="d-none"
								onchange={onFotoSelected}
							/>
							<Button
								color="primary"
								size="sm"
								onclick={() => fotoFileInput?.click()}
								disabled={uploadingFoto}
							>
								{#if uploadingFoto}
									<Spinner size="sm" class="me-1" />
								{:else}
									<Icon name="upload" class="me-1" />
								{/if}
								{$_('mannschaften.foto_upload')}
							</Button>
							{#if fotoUrl}
								<Button color="danger" size="sm" onclick={removeFoto} disabled={deletingFoto}>
									{#if deletingFoto}
										<Spinner size="sm" class="me-1" />
									{:else}
										<Icon name="trash" class="me-1" />
									{/if}
									{$_('mannschaften.foto_delete')}
								</Button>
							{/if}
							<small class="text-muted">{$_('mannschaften.foto_hint')}</small>
						</div>
					</div>
				</CardBody>
			</Card>
		{/if}
	{/if}
</Container>

<ConfirmModal
	open={removeMitgliedTarget !== null}
	title={$_('mannschaften.remove_mitglied_title')}
	message={$_('mannschaften.remove_mitglied_confirm', {
		values: { name: removeMitgliedTarget?.member_name ?? '' }
	})}
	confirmLabel={$_('mannschaften.remove_mitglied')}
	loading={removingMitglied}
	onConfirm={confirmRemoveMitglied}
	onCancel={() => (removeMitgliedTarget = null)}
/>
