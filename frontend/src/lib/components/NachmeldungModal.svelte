<script lang="ts">
	import {
		Modal,
		ModalHeader,
		ModalBody,
		ModalFooter,
		Button,
		Spinner,
		Alert,
		Icon
	} from '@sveltestrap/sveltestrap';
	import { auth } from '$lib/stores/auth.svelte';
	import { wettkampfApi, type Mannschaft, type Mannschaftsmitglied } from '$lib/api/wettkampf';
	import { vereineApi, type Vereinsmitglied } from '$lib/api/vereinsverwaltung';

	interface Props {
		open?: boolean;
		veranstaltungId: number;
		onClose: () => void;
		onSuccess: () => void;
	}

	let { open = false, veranstaltungId, onClose, onSuccess }: Props = $props();

	// ── data ─────────────────────────────────────────────────────────────────
	let mannschaften = $state<Mannschaft[]>([]);
	let vereinsmitglieder = $state<Vereinsmitglied[]>([]);
	let existingMitglieder = $state<Mannschaftsmitglied[]>([]);

	// ── form state ────────────────────────────────────────────────────────────
	let selectedMannschaftId = $state<number | ''>('');
	let mode = $state<'vorhanden' | 'neu'>('vorhanden');
	let selectedVmId = $state<number | ''>('');
	let vmSearch = $state('');
	let rueckennummer = $state<number | null>(null);

	let newVorname = $state('');
	let newNachname = $state('');
	let newGeburtsdatum = $state('');
	let newMitgliedsnummer = $state('');
	let newNationalitaet = $state('DE');
	let newBeitrittsdatum = $state(new Date().toISOString().slice(0, 10));

	// ── ui state ──────────────────────────────────────────────────────────────
	let loadingMannschaften = $state(false);
	let loadingVm = $state(false);
	let saving = $state(false);
	let error = $state('');
	let success = $state(false);

	// ── derived ───────────────────────────────────────────────────────────────
	const selectedMannschaft = $derived(
		mannschaften.find((m) => m.id === selectedMannschaftId) ?? null
	);

	const filteredVm = $derived(() => {
		const assignedIds = new Set(existingMitglieder.map((m) => m.vereinsmitglied_id));
		const available = vereinsmitglieder.filter((vm) => !assignedIds.has(vm.id));
		return vmSearch.trim().length < 1
			? available
			: available.filter((vm) =>
					`${vm.vorname} ${vm.nachname}`.toLowerCase().includes(vmSearch.toLowerCase())
			  );
	});

	const nextRnr = $derived(() => {
		if (existingMitglieder.length === 0) return 1;
		const max = Math.max(...existingMitglieder.map((m) => m.rueckennummer ?? 0));
		return max + 1;
	});

	// ── load on open ──────────────────────────────────────────────────────────
	$effect(() => {
		if (open) {
			resetForm();
			loadMannschaften();
		}
	});

	async function loadMannschaften() {
		loadingMannschaften = true;
		error = '';
		try {
			mannschaften = await wettkampfApi.listMannschaften(auth.accessToken!, {
				veranstaltung_id: veranstaltungId
			});
		} catch {
			error = 'Mannschaften konnten nicht geladen werden.';
		} finally {
			loadingMannschaften = false;
		}
	}

	async function onMannschaftChange() {
		selectedVmId = '';
		vmSearch = '';
		rueckennummer = null;
		vereinsmitglieder = [];
		existingMitglieder = [];
		if (!selectedMannschaft) return;

		loadingVm = true;
		error = '';
		try {
			[vereinsmitglieder, existingMitglieder] = await Promise.all([
				vereineApi.listMitglieder(auth.accessToken!, selectedMannschaft.verein_id),
				wettkampfApi.listMitglieder(auth.accessToken!, selectedMannschaft.id)
			]);
			rueckennummer = nextRnr();
		} catch {
			error = 'Vereinsmitglieder konnten nicht geladen werden.';
		} finally {
			loadingVm = false;
		}
	}

	// ── submit ────────────────────────────────────────────────────────────────
	async function submit() {
		if (!selectedMannschaft) return;
		saving = true;
		error = '';

		try {
			let vmId: number;

			if (mode === 'neu') {
				if (!newVorname || !newNachname || !newGeburtsdatum || !newMitgliedsnummer) {
					error = 'Bitte alle Pflichtfelder ausfüllen.';
					saving = false;
					return;
				}
				const created = await vereineApi.createMitglied(auth.accessToken!, {
					vorname: newVorname,
					nachname: newNachname,
					geburtsdatum: newGeburtsdatum,
					nationalitaet: newNationalitaet,
					mitgliedsnummer: newMitgliedsnummer,
					verein_id: selectedMannschaft.verein_id,
					beitrittsdatum: newBeitrittsdatum,
					kampfrichter: false
				});
				vmId = created.id;
			} else {
				if (!selectedVmId) {
					error = 'Bitte einen Schützen auswählen.';
					saving = false;
					return;
				}
				vmId = selectedVmId as number;
			}

			await wettkampfApi.addMitglied(auth.accessToken!, selectedMannschaft.id, {
				vereinsmitglied_id: vmId,
				rueckennummer: rueckennummer ?? undefined
			});

			success = true;
			onSuccess();
		} catch (e: unknown) {
			error = e instanceof Error ? e.message : 'Nachmeldung fehlgeschlagen.';
		} finally {
			saving = false;
		}
	}

	function resetForm() {
		selectedMannschaftId = '';
		mode = 'vorhanden';
		selectedVmId = '';
		vmSearch = '';
		rueckennummer = null;
		newVorname = '';
		newNachname = '';
		newGeburtsdatum = '';
		newMitgliedsnummer = '';
		newNationalitaet = 'DE';
		newBeitrittsdatum = new Date().toISOString().slice(0, 10);
		vereinsmitglieder = [];
		existingMitglieder = [];
		error = '';
		success = false;
	}

	function handleClose() {
		resetForm();
		onClose();
	}
</script>

<Modal isOpen={open} toggle={handleClose} size="lg">
	<ModalHeader toggle={handleClose}>
		<Icon name="person-plus" class="me-2" />Nachmeldung
	</ModalHeader>

	<ModalBody>
		{#if success}
			<Alert color="success" class="mb-3">
				<Icon name="check-circle-fill" class="me-2" />
				<strong>Nachmeldung erfolgreich!</strong>
				Die Lizenzen- und Rückennummern-PDF bitte neu herunterladen, um den neuen Schützen zu
				erfassen.
			</Alert>
			<Button color="secondary" onclick={handleClose}>Schließen</Button>
		{:else}
			{#if error}
				<Alert color="danger" dismissible class="mb-3">{error}</Alert>
			{/if}

			<!-- ── Mannschaft ──────────────────────────────────────────────── -->
			<div class="mb-3">
				<label class="form-label fw-semibold" for="nachmeldung-mannschaft">
					Mannschaft
				</label>
				{#if loadingMannschaften}
					<div class="text-muted small"><Spinner size="sm" class="me-1" />Lade…</div>
				{:else}
					<select
						id="nachmeldung-mannschaft"
						class="form-select"
						bind:value={selectedMannschaftId}
						onchange={onMannschaftChange}
					>
						<option value="">— Mannschaft wählen —</option>
						{#each mannschaften as m (m.id)}
							<option value={m.id}>{m.verein_name} {m.nummer}</option>
						{/each}
					</select>
				{/if}
			</div>

			{#if selectedMannschaft}
				<!-- ── Schütze ────────────────────────────────────────────── -->
				<div class="mb-3">
					<div class="fw-semibold mb-2">Schütze</div>

					<!-- Mode toggle -->
					<div class="btn-group w-100 mb-3" role="group">
						<button
							type="button"
							class="btn btn-sm {mode === 'vorhanden' ? 'btn-primary' : 'btn-outline-primary'}"
							onclick={() => { mode = 'vorhanden'; selectedVmId = ''; }}
						>
							<Icon name="person-check" class="me-1" />Vorhandenes Mitglied
						</button>
						<button
							type="button"
							class="btn btn-sm {mode === 'neu' ? 'btn-primary' : 'btn-outline-primary'}"
							onclick={() => { mode = 'neu'; selectedVmId = ''; }}
						>
							<Icon name="person-plus" class="me-1" />Neues Mitglied anlegen
						</button>
					</div>

					{#if loadingVm}
						<div class="text-muted small"><Spinner size="sm" class="me-1" />Lade Vereinsmitglieder…</div>
					{:else if mode === 'vorhanden'}
						<!-- Search + select existing Vereinsmitglied -->
						<input
							type="text"
							class="form-control form-control-sm mb-2"
							placeholder="Name suchen…"
							bind:value={vmSearch}
						/>
						<select class="form-select" bind:value={selectedVmId} size="6" style="min-height:120px">
							<option value="">— Schützen wählen —</option>
							{#each filteredVm() as vm (vm.id)}
								<option value={vm.id}>{vm.nachname}, {vm.vorname}</option>
							{/each}
						</select>
						{#if filteredVm().length === 0 && vmSearch}
							<div class="text-muted small mt-1">Kein Mitglied gefunden.</div>
						{/if}
					{:else}
						<!-- New Vereinsmitglied form -->
						<div class="row g-2">
							<div class="col-6">
								<label class="form-label form-label-sm" for="nm-vorname">Vorname *</label>
								<input id="nm-vorname" type="text" class="form-control form-control-sm" bind:value={newVorname} />
							</div>
							<div class="col-6">
								<label class="form-label form-label-sm" for="nm-nachname">Nachname *</label>
								<input id="nm-nachname" type="text" class="form-control form-control-sm" bind:value={newNachname} />
							</div>
							<div class="col-6">
								<label class="form-label form-label-sm" for="nm-geburtsdatum">Geburtsdatum *</label>
								<input id="nm-geburtsdatum" type="date" class="form-control form-control-sm" bind:value={newGeburtsdatum} />
							</div>
							<div class="col-6">
								<label class="form-label form-label-sm" for="nm-mitgliedsnummer">Mitgliedsnummer *</label>
								<input id="nm-mitgliedsnummer" type="text" class="form-control form-control-sm" placeholder="DSB12345" bind:value={newMitgliedsnummer} />
							</div>
							<div class="col-6">
								<label class="form-label form-label-sm" for="nm-nationalitaet">Nationalität</label>
								<input id="nm-nationalitaet" type="text" class="form-control form-control-sm" maxlength="2" bind:value={newNationalitaet} />
							</div>
							<div class="col-6">
								<label class="form-label form-label-sm" for="nm-beitrittsdatum">Beitrittsdatum</label>
								<input id="nm-beitrittsdatum" type="date" class="form-control form-control-sm" bind:value={newBeitrittsdatum} />
							</div>
							<div class="col-12">
								<div class="text-muted small">Verein: <strong>{selectedMannschaft.verein_name}</strong></div>
							</div>
						</div>
					{/if}
				</div>

				<!-- ── Rückennummer ───────────────────────────────────────── -->
				<div class="mb-1">
					<label class="form-label fw-semibold" for="nachmeldung-rnr">Rückennummer</label>
					<input
						id="nachmeldung-rnr"
						type="number"
						class="form-control"
						style="max-width: 140px"
						min="1"
						bind:value={rueckennummer}
					/>
					<div class="form-text">Nächste freie Nummer vorbelegt.</div>
				</div>
			{/if}
		{/if}
	</ModalBody>

	{#if !success}
		<ModalFooter>
			<Button color="secondary" onclick={handleClose} disabled={saving}>
				<Icon name="x-lg" class="me-1" />Abbrechen
			</Button>
			<Button
				color="success"
				onclick={submit}
				disabled={saving || !selectedMannschaft || (mode === 'vorhanden' && !selectedVmId)}
			>
				{#if saving}<Spinner size="sm" class="me-1" />{/if}
				<Icon name="person-check" class="me-1" />Nachmeldung speichern
			</Button>
		</ModalFooter>
	{/if}
</Modal>
