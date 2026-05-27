<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import {
		wettkampfApi,
		type Veranstaltung,
		type Wettkampftag,
		type CreateWettkampftagData,
		type Mannschaft
	} from '$lib/api/wettkampf';
	import { adminApi, type AdminUser } from '$lib/api/admin';
	import { vereineApi, type Verein } from '$lib/api/vereinsverwaltung';
	import { APIError } from '$lib/api/client';
	import {
		Container, Button, Spinner, Alert, Badge, Icon, Form, FormGroup, Label, Input,
		Card, CardBody, CardHeader
	} from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import FormField from '$lib/components/FormField.svelte';

	const PHASE_COLORS: Record<number, string> = { 1: 'secondary', 2: 'primary', 3: 'success' };
	const GROESSE_OPTIONS = [4, 6, 8];

	const isNew = $derived($page.params.id === 'neu');
	const veranstaltungId = $derived(isNew ? null : Number($page.params.id));

	const canEdit = $derived(
		!!(auth.user?.is_staff || auth.hasPermission(isNew ? 'wettkampf.add_veranstaltung' : 'wettkampf.change_veranstaltung'))
	);

	$effect(() => {
		if (auth.initialized && !canEdit) goto('/verwaltung/veranstaltungen');
	});

	// ── form state ────────────────────────────────────────────────────────────

	let veranstaltung = $state<Veranstaltung | null>(null);
	let name = $state('');
	let sportjahr = $state<number>(new Date().getFullYear());
	let ligaId = $state<number | null>(null);
	let ligaleiterId = $state<number | null>(null);
	let meldedeadline = $state('');
	let groesse = $state<4 | 6 | 8>(8);
	let phase = $state<1 | 2 | 3>(1);

	// ── reference data ────────────────────────────────────────────────────────

	let ligen = $state<{ id: number; name: string }[]>([]);
	let users = $state<AdminUser[]>([]);

	// ── wettkampftage ─────────────────────────────────────────────────────────

	let wettkampftage = $state<Wettkampftag[]>([]);
	let vereine = $state<Verein[]>([]);
	let showAddTag = $state(false);
	// veranstaltung_id wird beim Anlegen mitgeschickt (URL-Konflikt-Fix)
	const emptyTag = (): CreateWettkampftagData => ({
		veranstaltung_id: veranstaltungId ?? 0,
		tag: 1,
		datum: '',
		strasse: '',
		plz: '',
		ortsname: '',
		ortsinfo: '',
		beginn: '',
		ausrichter_id: null
	});
	let newTag = $state<CreateWettkampftagData>(emptyTag());
	let editingTagId = $state<number | null>(null);
	let editTagData = $state<Partial<Wettkampftag>>({});
	let savingTag = $state(false);
	let deleteTagTarget = $state<Wettkampftag | null>(null);
	let deletingTag = $state(false);
	let tagError = $state('');

	// ── Mannschaften ─────────────────────────────────────────────────────────
	/** In der Veranstaltung eingeschriebene Mannschaften */
	let mannschaften = $state<Mannschaft[]>([]);
	/** Pool-Mannschaften des gleichen Sportjahres (noch nicht eingeschrieben) */
	let poolMannschaften = $state<Mannschaft[]>([]);
	let selectedPoolId = $state<number | null>(null);
	let assigningId = $state<number | null>(null);
	let unassigningId = $state<number | null>(null);
	let mannschaftenError = $state('');
	let showPoolSelect = $state(false);

	// ── loading/saving ────────────────────────────────────────────────────────

	let loading = $state(true);
	let saving = $state(false);
	let error = $state('');

	const isLocked = $derived(phase === 3);
	const canSave = $derived(!!(name && ligaId && ligaleiterId && meldedeadline && groesse));

	onMount(async () => {
		if (!auth.initialized) return;
		await loadAll();
	});

	$effect(() => {
		if (auth.initialized && canEdit) loadAll();
	});

	async function loadAll() {
		loading = true;
		error = '';
		try {
			const [l, u, v] = await Promise.all([
				wettkampfApi.listLigen(auth.accessToken!),
				adminApi.listUsers(auth.accessToken!).catch(() => [] as AdminUser[]),
				vereineApi.listVereine(auth.accessToken!)
			]);
			ligen = l;
			users = u;
			vereine = v;

			if (!isNew && veranstaltungId) {
				const [va, tage] = await Promise.all([
					wettkampfApi.getVeranstaltung(auth.accessToken!, veranstaltungId),
					wettkampfApi.listWettkampftage(auth.accessToken!, veranstaltungId)
				]);
				veranstaltung = va;
				name = va.name;
				sportjahr = va.sportjahr;
				ligaId = va.liga_id;
				ligaleiterId = va.ligaleiter_id;
				meldedeadline = va.meldedeadline;
				groesse = va.groesse as 4 | 6 | 8;
				phase = va.phase;
				wettkampftage = tage;
				newTag.tag = tage.length + 1;
				// Eingeschriebene Mannschaften und Pool laden
				await loadMannschaften(va.sportjahr);
			} else {
				// pre-fill ligaleiter with current user
				ligaleiterId = auth.user?.id ?? null;
			}
		} catch {
			error = $_('veranstaltungen.error_load');
		} finally {
			loading = false;
		}
	}

	async function save(e: Event) {
		e.preventDefault();
		if (!canSave) return;
		saving = true;
		error = '';
		try {
			const payload = {
				name,
				sportjahr,
				liga_id: ligaId!,
				ligaleiter_id: ligaleiterId!,
				meldedeadline,
				groesse: groesse as 4 | 6 | 8
			};
			if (isNew) {
				await wettkampfApi.createVeranstaltung(auth.accessToken!, payload);
				goto('/verwaltung/veranstaltungen');
			} else {
				await wettkampfApi.updateVeranstaltung(auth.accessToken!, veranstaltungId!, payload);
				error = '';
			}
		} catch (e) {
			error =
				e instanceof APIError && e.status === 409
					? $_('veranstaltungen.error_duplicate')
					: $_('veranstaltungen.error_save');
		} finally {
			saving = false;
		}
	}

	async function setPhase(newPhase: 1 | 2 | 3) {
		if (!veranstaltungId) return;
		try {
			await wettkampfApi.updateVeranstaltung(auth.accessToken!, veranstaltungId, {
				phase: newPhase
			});
			phase = newPhase;
			if (veranstaltung) veranstaltung = { ...veranstaltung, phase: newPhase };
		} catch {
			error = $_('veranstaltungen.error_save');
		}
	}

	// ── Wettkampftage ────────────────────────────────────────────────────────

	async function addTag(e: Event) {
		e.preventDefault();
		if (!veranstaltungId || !newTag.datum) return;
		savingTag = true;
		tagError = '';
		try {
			const created = await wettkampfApi.createWettkampftag(auth.accessToken!, newTag);
			wettkampftage = [...wettkampftage, created].sort((a, b) => a.tag - b.tag);
			showAddTag = false;
			newTag = { ...emptyTag(), tag: wettkampftage.length + 1 };
		} catch {
			tagError = $_('veranstaltungen.error_save');
		} finally {
			savingTag = false;
		}
	}

	function startEditTag(w: Wettkampftag) {
		editingTagId = w.id;
		editTagData = { ...w };
		tagError = '';
	}

	async function saveTag() {
		if (!editingTagId) return;
		savingTag = true;
		tagError = '';
		try {
			const updated = await wettkampfApi.updateWettkampftag(auth.accessToken!, editingTagId, {
				tag: editTagData.tag,
				datum: editTagData.datum,
				strasse: editTagData.strasse,
				plz: editTagData.plz,
				ortsname: editTagData.ortsname,
				ortsinfo: editTagData.ortsinfo,
				beginn: editTagData.beginn,
				ausrichter_id: editTagData.ausrichter_id
			});
			wettkampftage = wettkampftage.map((w) => (w.id === updated.id ? updated : w));
			editingTagId = null;
		} catch {
			tagError = $_('veranstaltungen.error_save');
		} finally {
			savingTag = false;
		}
	}

	// ── Mannschaften-Funktionen ───────────────────────────────────────────────

	async function loadMannschaften(sj: number) {
		if (!veranstaltungId) return;
		try {
			// Parallel: eingeschriebene Mannschaften + Pool des gleichen Sportjahres
			const [assigned, pool] = await Promise.all([
				wettkampfApi.listMannschaften(auth.accessToken!, { veranstaltung_id: veranstaltungId }),
				wettkampfApi.listMannschaften(auth.accessToken!, { sportjahr: sj, pool: true })
			]);
			mannschaften = assigned;
			poolMannschaften = pool;
		} catch {
			mannschaftenError = $_('mannschaften.error_load');
		}
	}

	async function assignFromPool() {
		if (!selectedPoolId || !veranstaltungId) return;
		assigningId = selectedPoolId;
		mannschaftenError = '';
		try {
			const m = await wettkampfApi.assignMannschaft(auth.accessToken!, selectedPoolId, {
				veranstaltung_id: veranstaltungId
			});
			// Aus Pool entfernen, zur eingeschriebenen Liste hinzufügen
			poolMannschaften = poolMannschaften.filter((x) => x.id !== m.id);
			mannschaften = [...mannschaften, m];
			selectedPoolId = null;
			showPoolSelect = false;
		} catch {
			mannschaftenError = $_('mannschaften.error_assign');
		} finally {
			assigningId = null;
		}
	}

	async function unassign(m: Mannschaft) {
		unassigningId = m.id;
		mannschaftenError = '';
		try {
			const updated = await wettkampfApi.unassignMannschaft(auth.accessToken!, m.id);
			// Aus Liste entfernen, in Pool verschieben
			mannschaften = mannschaften.filter((x) => x.id !== m.id);
			poolMannschaften = [...poolMannschaften, updated];
		} catch {
			mannschaftenError = $_('mannschaften.error_unassign');
		} finally {
			unassigningId = null;
		}
	}

	async function confirmDeleteTag() {
		if (!deleteTagTarget) return;
		deletingTag = true;
		try {
			await wettkampfApi.deleteWettkampftag(auth.accessToken!, deleteTagTarget.id);
			wettkampftage = wettkampftage.filter((x) => x.id !== deleteTagTarget!.id);
			deleteTagTarget = null;
		} catch {
			tagError = $_('veranstaltungen.error_delete');
			deleteTagTarget = null;
		} finally {
			deletingTag = false;
		}
	}
</script>

<Container class="py-4" style="max-width:780px">
	<Breadcrumb items={[
		{ label: $_('verwaltung.title'), href: '/verwaltung' },
		{ label: $_('veranstaltungen.title'), href: '/verwaltung/veranstaltungen' },
		{ label: isNew ? $_('veranstaltungen.create_title') : (name || '…') }
	]} />
	<div class="d-flex align-items-center gap-2 mb-4 flex-wrap">
		<h1 class="h4 mb-0">
			{isNew ? $_('veranstaltungen.create_title') : $_('veranstaltungen.edit_title')}
		</h1>
		{#if !isNew && veranstaltung}
			<Badge color={PHASE_COLORS[phase]}>{$_(`veranstaltungen.phase_${phase}`)}</Badge>
		{/if}
	</div>

	{#if error}
		<Alert color="danger" dismissible>{error}</Alert>
	{/if}

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<!-- ── Stammdaten ─────────────────────────────────────────────────── -->
		<Card class="mb-4 shadow-sm border-0">
			<CardBody class="p-4">
				<Form onsubmit={save}>
					<FormGroup class="mb-3">
						<Label for="name">{$_('veranstaltungen.name')}</Label>
						<div class="input-group">
							<span class="input-group-text"><Icon name="calendar-event" /></span>
							<input
								id="name"
								class="form-control"
								bind:value={name}
								placeholder={$_('veranstaltungen.name_placeholder')}
								required
								disabled={isLocked}
							/>
						</div>
					</FormGroup>

					<div class="row g-3 mb-3">
						<div class="col-sm-6">
							<FormGroup>
								<Label for="liga">{$_('veranstaltungen.liga')}</Label>
								<select id="liga" class="form-select" bind:value={ligaId} required disabled={isLocked || phase === 2}>
									<option value={null} disabled>— Liga wählen —</option>
									{#each ligen as l (l.id)}
										<option value={l.id}>{l.name}</option>
									{/each}
								</select>
							</FormGroup>
						</div>
						<div class="col-sm-6">
							<FormGroup>
								<Label for="sportjahr">{$_('veranstaltungen.sportjahr')}</Label>
								<Input
									id="sportjahr"
									type="number"
									bind:value={sportjahr}
									min={2000}
									max={2100}
									required
									disabled={isLocked || phase === 2}
								/>
							</FormGroup>
						</div>
					</div>

					<div class="row g-3 mb-3">
						<div class="col-sm-6">
							<FormGroup>
								<Label for="meldedeadline">{$_('veranstaltungen.meldedeadline')}</Label>
								<Input
									id="meldedeadline"
									type="date"
									bind:value={meldedeadline}
									required
									disabled={isLocked}
								/>
							</FormGroup>
						</div>
						<div class="col-sm-6">
							<FormGroup>
								<Label for="groesse">{$_('veranstaltungen.groesse')}</Label>
								<select id="groesse" class="form-select" bind:value={groesse} required disabled={isLocked || phase === 2}>
									{#each GROESSE_OPTIONS as g (g)}
										<option value={g}>{g} Teams</option>
									{/each}
								</select>
								<div class="form-text">{$_('veranstaltungen.groesse_hint')}</div>
							</FormGroup>
						</div>
					</div>

					<FormGroup class="mb-4">
						<Label for="ligaleiter">{$_('veranstaltungen.ligaleiter')}</Label>
						{#if users.length > 0}
							<select id="ligaleiter" class="form-select" bind:value={ligaleiterId} required disabled={isLocked}>
								<option value={null} disabled>— Ligaleiter wählen —</option>
								{#each users as u (u.id)}
									<option value={u.id}>{u.username} ({u.email})</option>
								{/each}
							</select>
						{:else}
							<input
								class="form-control"
								value={veranstaltung?.ligaleiter_email ?? auth.user?.email ?? '—'}
								disabled
							/>
						{/if}
					</FormGroup>

					{#if !isLocked}
						<div class="d-flex gap-2">
							<Button type="submit" color="success" disabled={saving || !canSave}>
								{#if saving}<Spinner size="sm" class="me-1" />{/if}
								{$_('vereine.save')}
							</Button>
							<Button color="outline-secondary" href="/verwaltung/veranstaltungen">
								{$_('vereine.cancel')}
							</Button>
						</div>
					{/if}
				</Form>
			</CardBody>
		</Card>

		<!-- ── Phasen-Steuerung ───────────────────────────────────────────── -->
		{#if !isNew}
			<Card class="mb-4 shadow-sm border-0">
				<CardHeader class="bg-transparent fw-semibold">{$_('veranstaltungen.phase')}</CardHeader>
				<CardBody class="d-flex gap-2 flex-wrap">
					<Button
						color={phase === 2 ? 'primary' : 'outline-primary'}
						size="sm"
						disabled={phase !== 1}
						onclick={() => setPhase(2)}
					>
						{$_('veranstaltungen.phase_2')}
					</Button>
					<Button
						color={phase === 3 ? 'success' : 'outline-success'}
						size="sm"
						disabled={phase !== 2}
						onclick={() => setPhase(3)}
					>
						{$_('veranstaltungen.phase_3')}
					</Button>
					<span class="text-muted small align-self-center ms-1">
						{$_(`veranstaltungen.phase_${phase}`)}
					</span>
				</CardBody>
			</Card>

			<!-- ── Wettkampftage ─────────────────────────────────────────── -->
			<Card class="shadow-sm border-0">
				<CardHeader class="bg-transparent d-flex justify-content-between align-items-center">
					<span class="fw-semibold">{$_('veranstaltungen.wettkampftage')}</span>
					{#if !isLocked}
						<Button color="success" size="sm" onclick={() => (showAddTag = !showAddTag)}>
							<Icon name="plus-lg" class="me-1" />{$_('veranstaltungen.wettkampftag_new')}
						</Button>
					{/if}
				</CardHeader>
				<CardBody class="p-0">
					{#if tagError}
						<Alert color="danger" class="m-3 mb-0">{tagError}</Alert>
					{/if}

					<!-- Neues Tag Formular -->
					{#if showAddTag}
						<div class="p-3 border-bottom bg-light">
							<Form onsubmit={addTag}>
								<div class="row g-2 align-items-end">
									<div class="col-6 col-sm-2">
										<Label class="small">{$_('veranstaltungen.wettkampftag_tag')}</Label>
										<Input type="number" bind:value={newTag.tag} min={1} required />
									</div>
									<div class="col-6 col-sm-3">
										<Label class="small">{$_('veranstaltungen.wettkampftag_datum')}</Label>
										<Input type="date" bind:value={newTag.datum} required />
									</div>
									<div class="col-sm-3">
										<Label class="small">{$_('veranstaltungen.wettkampftag_ortsname')}</Label>
										<Input bind:value={newTag.ortsname} placeholder="Ort" />
									</div>
									<div class="col-6 col-sm-2">
										<Label class="small">{$_('veranstaltungen.wettkampftag_beginn')}</Label>
										<Input bind:value={newTag.beginn} placeholder="10:00" />
									</div>
									<div class="col-6 col-sm-2 d-flex gap-1">
										<Button type="submit" color="success" size="sm" disabled={savingTag}>
											{#if savingTag}<Spinner size="sm" />{:else}<Icon name="check" />{/if}
										</Button>
										<Button
											color="outline-secondary"
											size="sm"
											onclick={() => (showAddTag = false)}
										>
											<Icon name="x" />
										</Button>
									</div>
								</div>
								<!-- optional fields -->
								<div class="row g-2 mt-1">
									<div class="col-sm-4">
										<Label class="small">{$_('veranstaltungen.wettkampftag_strasse')}</Label>
										<Input bind:value={newTag.strasse} placeholder="Straße" />
									</div>
									<div class="col-3 col-sm-2">
										<Label class="small">{$_('veranstaltungen.wettkampftag_plz')}</Label>
										<Input bind:value={newTag.plz} placeholder="PLZ" />
									</div>
									<div class="col-sm-3">
										<Label class="small">{$_('veranstaltungen.wettkampftag_ortsinfo')}</Label>
										<Input bind:value={newTag.ortsinfo} placeholder="Ortsinfo" />
									</div>
									<div class="col-sm-3">
										<Label class="small">{$_('veranstaltungen.wettkampftag_ausrichter')}</Label>
										<select class="form-select form-select-sm" bind:value={newTag.ausrichter_id}>
											<option value={null}>{$_('veranstaltungen.wettkampftag_none')}</option>
											{#each vereine as v (v.id)}
												<option value={v.id}>{v.name}</option>
											{/each}
										</select>
									</div>
								</div>
							</Form>
						</div>
					{/if}

					<!-- Tabelle -->
					{#if wettkampftage.length === 0 && !showAddTag}
						<p class="text-muted text-center py-4 mb-0">{$_('datatable.empty')}</p>
					{:else}
						<div class="table-responsive">
							<table class="table table-striped table-hover align-middle mb-0">
								<thead class="table-light">
									<tr>
										<th>{$_('veranstaltungen.wettkampftag_tag')}</th>
										<th>{$_('veranstaltungen.wettkampftag_datum')}</th>
										<th>{$_('veranstaltungen.wettkampftag_ortsname')}</th>
										<th>{$_('veranstaltungen.wettkampftag_beginn')}</th>
										<th>{$_('veranstaltungen.wettkampftag_ausrichter')}</th>
										<th class="text-end">{$_('datatable.actions')}</th>
									</tr>
								</thead>
								<tbody>
									{#each wettkampftage as w (w.id)}
										{#if editingTagId === w.id}
											<!-- Zeile 1: Pflichtfelder -->
											<tr class="table-warning">
												<td><Input type="number" bind:value={editTagData.tag} min={1} style="width:70px" /></td>
												<td><Input type="date" bind:value={editTagData.datum} style="width:150px" /></td>
												<td><Input bind:value={editTagData.ortsname} placeholder="Ort" /></td>
												<td><Input bind:value={editTagData.beginn} placeholder="10:00" style="width:90px" /></td>
												<td>
													<select class="form-select form-select-sm" bind:value={editTagData.ausrichter_id}>
														<option value={null}>{$_('veranstaltungen.wettkampftag_none')}</option>
														{#each vereine as v (v.id)}
															<option value={v.id}>{v.name}</option>
														{/each}
													</select>
												</td>
												<td class="text-end">
													<Button color="success" size="sm" onclick={saveTag} disabled={savingTag} class="me-1">
														{#if savingTag}<Spinner size="sm" />{:else}<Icon name="check" />{/if}
													</Button>
													<Button color="outline-secondary" size="sm" onclick={() => (editingTagId = null)}>
														<Icon name="x" />
													</Button>
												</td>
											</tr>
											<!-- Zeile 2: optionale Adressfelder -->
											<tr class="table-warning border-top-0">
												<td colspan="6" class="pt-0 pb-2">
													<div class="row g-2">
														<div class="col-sm-4">
															<Label class="small">{$_('veranstaltungen.wettkampftag_strasse')}</Label>
															<Input bind:value={editTagData.strasse} placeholder="Straße" bsSize="sm" />
														</div>
														<div class="col-3 col-sm-2">
															<Label class="small">{$_('veranstaltungen.wettkampftag_plz')}</Label>
															<Input bind:value={editTagData.plz} placeholder="PLZ" bsSize="sm" />
														</div>
														<div class="col-sm-6">
															<Label class="small">{$_('veranstaltungen.wettkampftag_ortsinfo')}</Label>
															<Input bind:value={editTagData.ortsinfo} placeholder="Ortsinfo" bsSize="sm" />
														</div>
													</div>
												</td>
											</tr>
										{:else}
											<tr>
												<td class="fw-semibold">Tag {w.tag}</td>
												<td>{w.datum}</td>
												<td>{w.ortsname || '—'}</td>
												<td>{w.beginn || '—'}</td>
												<td class="text-muted small">{w.ausrichter_name || '—'}</td>
												<td class="text-end">
													{#if phase === 2}
														<Button
															color="primary"
															size="sm"
															href="/durchfuehrung/{w.id}"
															class="me-1"
														>
															<Icon name="play-fill" class="me-1" />Durchführen
														</Button>
													{/if}
													{#if !isLocked}
														<Button color="outline-primary" size="sm" onclick={() => startEditTag(w)} class="me-1">
															<Icon name="pencil" />
														</Button>
														<Button
															color="outline-danger"
															size="sm"
															onclick={() => (deleteTagTarget = w)}
														>
															<Icon name="trash" />
														</Button>
													{/if}
												</td>
											</tr>
										{/if}
									{/each}
								</tbody>
							</table>
						</div>
					{/if}
				</CardBody>
			</Card>

			<!-- ── Gemeldete Mannschaften ──────────────────────────────── -->
			<Card class="mt-4 shadow-sm border-0">
				<CardHeader class="bg-transparent d-flex justify-content-between align-items-center flex-wrap gap-2">
					<span class="fw-semibold">
						<Icon name="people-fill" class="me-1" />{$_('mannschaften.pool_section')}
						<!-- Kapazitätsanzeige: gemeldete Teams vs. Veranstaltungs-Limit -->
						<span class="text-muted fw-normal small ms-2">
							{$_('mannschaften.capacity_hint', { values: { count: mannschaften.length, max: groesse } })}
						</span>
					</span>
					{#if !isLocked}
						<Button color="success" size="sm" onclick={() => (showPoolSelect = !showPoolSelect)} disabled={mannschaften.length >= groesse}>
							<Icon name="plus-lg" class="me-1" />{$_('mannschaften.assign_from_pool')}
						</Button>
					{/if}
				</CardHeader>
				<CardBody class="p-0">
					{#if mannschaftenError}
						<Alert color="danger" class="m-3 mb-0">{mannschaftenError}</Alert>
					{/if}

					<!-- Pool-Auswahl: zeigt ungemeldete Teams des gleichen Sportjahres -->
					{#if showPoolSelect && !isLocked}
						<div class="p-3 border-bottom bg-light d-flex gap-2 align-items-end flex-wrap">
							<div class="flex-grow-1">
								<Label class="small">{$_('mannschaften.select_pool_team')}</Label>
								<select class="form-select form-select-sm" bind:value={selectedPoolId}>
									<option value={null} disabled>— {$_('mannschaften.select_pool_team')} —</option>
									{#each poolMannschaften as pm (pm.id)}
										<option value={pm.id}>{pm.verein_name} {pm.nummer}</option>
									{/each}
								</select>
								{#if poolMannschaften.length === 0}
									<div class="form-text text-muted">{$_('mannschaften.keine_pool')}</div>
								{/if}
							</div>
							<Button color="success" size="sm" disabled={!selectedPoolId || assigningId !== null} onclick={assignFromPool}>
								{#if assigningId}<Spinner size="sm" />{:else}<Icon name="check" />{/if}
								{$_('mannschaften.assign')}
							</Button>
							<Button color="outline-secondary" size="sm" onclick={() => (showPoolSelect = false)}>
								<Icon name="x" />
							</Button>
						</div>
					{/if}

					{#if mannschaften.length === 0}
						<p class="text-muted text-center py-4 mb-0">{$_('mannschaften.keine')}</p>
					{:else}
						<div class="table-responsive">
							<table class="table table-striped table-hover align-middle mb-0">
								<thead class="table-light">
									<tr>
										<th style="width:60px">{$_('mannschaften.nummer')}</th>
										<th>{$_('vereine.name')}</th>
										<th>{$_('mannschaften.mitglieder')}</th>
										{#if !isLocked}<th class="text-end">{$_('mitglieder.actions')}</th>{/if}
									</tr>
								</thead>
								<tbody>
									{#each mannschaften as m (m.id)}
										<tr>
											<!-- Nummer = Liga-Rang des Vereins (berechnet vom Backend nach Hierarchie) -->
											<td class="fw-semibold">{m.nummer}</td>
											<td>{m.verein_name}</td>
											<td>{m.mitglieder_count}</td>
											{#if !isLocked}
												<td class="text-end">
													<Button color="outline-primary" size="sm" href="/verwaltung/mannschaften/{m.id}" class="me-1">
														<Icon name="people" />
													</Button>
													<!-- Abmelden → zurück in den Pool -->
													<Button color="outline-danger" size="sm" disabled={unassigningId === m.id} onclick={() => unassign(m)}>
														{#if unassigningId === m.id}<Spinner size="sm" />{:else}<Icon name="x-circle" />{/if}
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
		{/if}
	{/if}
</Container>

<ConfirmModal
	open={deleteTagTarget !== null}
	title={$_('veranstaltungen.confirm_delete_tag_title')}
	message={$_('veranstaltungen.confirm_delete_tag', { values: { tag: deleteTagTarget?.tag ?? '' } })}
	loading={deletingTag}
	onConfirm={confirmDeleteTag}
	onCancel={() => (deleteTagTarget = null)}
/>
