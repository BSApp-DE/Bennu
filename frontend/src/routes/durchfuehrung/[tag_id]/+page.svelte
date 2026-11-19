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
		type WettkampftagToken,
		type TabellenEintrag,
		type Begegnung
	} from '$lib/api/wettkampf';
	import type { DokumentTyp } from '$lib/api/druckvorlagen';
	import {
		Container,
		Button,
		Spinner,
		Badge,
		Icon,
		Card,
		CardBody,
		CardHeader
	} from '@sveltestrap/sveltestrap';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import LigaTabelle from '$lib/components/LigaTabelle.svelte';
	import NachmeldungModal from '$lib/components/NachmeldungModal.svelte';
	import DruckModal from '$lib/components/DruckModal.svelte';

	const wettkampftagId = $derived(Number($page.params.tag_id));

	// ── data ─────────────────────────────────────────────────────────────────

	let veranstaltung = $state<Veranstaltung | null>(null);
	let wettkampftag = $state<Wettkampftag | null>(null);
	let tabelle = $state<TabellenEintrag[]>([]);
	let begegnungen = $state<Begegnung[]>([]);

	let loading = $state(true);

	// ── drag & drop for Startaufstellung ─────────────────────────────────────

	let dragSourceIdx = $state<number | null>(null);
	let dragOverIdx = $state<number | null>(null);
	let savingStartaufstellung = $state(false);
	let startaufstellungSaved = $state(false);

	// ── spielplan ─────────────────────────────────────────────────────────────

	let creatingSpielplan = $state(false);
	let deletingSpielplan = $state(false);
	let confirmDeleteSpielplan = $state(false);
	let advancingBracket = $state(false);

	// ── nachmeldung ───────────────────────────────────────────────────────────

	let nachmeldungOpen = $state(false);

	// ── druckdaten ────────────────────────────────────────────────────────────

	// Alle Dokumenttypen laufen über die PDFme-Engine (DruckModal statt Direkt-Download) —
	// null = Modal geschlossen, sonst gewählter Dokumenttyp
	let druckModalDokumentTyp = $state<DokumentTyp | null>(null);

	// ── app token ────────────────────────────────────────────────────────────

	let appToken = $state<WettkampftagToken | null>(null);
	let appTokenLoaded = $state(false);
	let appTokenLoading = $state(false);
	let generatingToken = $state(false);
	let deletingToken = $state(false);

	async function loadAppToken() {
		appTokenLoading = true;
		try {
			appToken = await wettkampfApi.getWettkampftagToken(auth.accessToken!, wettkampftagId);
		} catch {
			appToken = null;
		} finally {
			appTokenLoaded = true;
			appTokenLoading = false;
		}
	}

	async function generateAppToken() {
		generatingToken = true;
		try {
			appToken = await wettkampfApi.generateWettkampftagToken(auth.accessToken!, wettkampftagId);
		} catch (e) {
			toastFromError(e);
		} finally {
			generatingToken = false;
		}
	}

	async function deleteAppToken() {
		deletingToken = true;
		try {
			await wettkampfApi.deleteWettkampftagToken(auth.accessToken!, wettkampftagId);
			appToken = null;
		} catch (e) {
			toastFromError(e);
		} finally {
			deletingToken = false;
		}
	}

	// ── permissions ──────────────────────────────────────────────────────────

	const canManage = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_wettkampftag'))
	);
	// Zugangscode für die Extern-App: nur Staff und Ligaleiter, nicht der Ausrichter (#118)
	const canManageToken = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga'))
	);

	// Spielplan erstellen/löschen und Startaufstellung verwalten: nur Ligaleiter/Staff
	const canManageSpielplan = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga'))
	);

	const canEnterResults = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission('wettkampf.change_match') ||
			auth.hasPermission('wettkampf.add_passe')
		)
	);

	// Urkunden drucken: Ligaleiter/Admin/Ausrichter (view_druckvorlage), nicht Sportleiter
	// (Issue #82) — spiegelt exakt das Backend-Gate in `druckvorlage.py`.
	const canPrintUrkunden = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.view_druckvorlage'))
	);

	// Mannschaftsschilder und Aushang drucken: Ligaleiter/Admin/Ausrichter, nicht Sportleiter (Issue #15, #126) —
	// spiegelt exakt das Backend-Gate in `veranstaltung.py` (change_liga ODER run_wettkampftag).
	const canPrintMannschaftsschilder = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission('wettkampf.change_liga') ||
			auth.hasPermission('wettkampf.run_wettkampftag')
		)
	);

	// Nachmeldung: Ligaleiter/Staff immer; Ausrichter nur ±1 Tag um den Wettkampftag
	const canNachmelden = $derived(() => {
		if (auth.user?.is_staff || auth.hasPermission('wettkampf.change_wettkampftag')) return true;
		if (auth.hasPermission('wettkampf.run_wettkampftag') && wettkampftag?.date) {
			const tagDate = new Date(wettkampftag.date);
			const today = new Date();
			tagDate.setHours(0, 0, 0, 0);
			today.setHours(0, 0, 0, 0);
			const diffDays = Math.abs(tagDate.getTime() - today.getTime()) / (24 * 60 * 60 * 1000);
			return diffDays <= 1;
		}
		return false;
	});

	// Bracket fortschalten: Ligaleiter/Staff immer; Ausrichter nur ±1 Tag um den Wettkampftag
	const canAdvanceBracket = $derived(() => {
		if (auth.user?.is_staff || auth.hasPermission('wettkampf.change_match')) return true;
		if (auth.hasPermission('wettkampf.run_wettkampftag') && wettkampftag?.date) {
			const tagDate = new Date(wettkampftag.date);
			const today = new Date();
			tagDate.setHours(0, 0, 0, 0);
			today.setHours(0, 0, 0, 0);
			const diffDays = Math.abs(tagDate.getTime() - today.getTime()) / (24 * 60 * 60 * 1000);
			return diffDays <= 1;
		}
		return false;
	});

	// Tabellen-Vorteil setzen/entfernen (Issue #71): Ligaleiter/Staff immer; Ausrichter nur ±1 Tag
	const canManageVorteil = $derived(() => {
		if (auth.user?.is_staff || auth.hasPermission('wettkampf.change_wettkampftag')) return true;
		if (auth.hasPermission('wettkampf.run_wettkampftag') && wettkampftag?.date) {
			const tagDate = new Date(wettkampftag.date);
			const today = new Date();
			tagDate.setHours(0, 0, 0, 0);
			today.setHours(0, 0, 0, 0);
			const diffDays = Math.abs(tagDate.getTime() - today.getTime()) / (24 * 60 * 60 * 1000);
			return diffDays <= 1;
		}
		return false;
	});

	// ── computed ──────────────────────────────────────────────────────────────

	const spielplanExists = $derived(begegnungen.length > 0);

	const rounds = $derived(() => {
		const map = new Map<number, Begegnung[]>();
		for (const b of begegnungen) {
			if (!map.has(b.nr)) map.set(b.nr, []);
			map.get(b.nr)!.push(b);
		}
		return Array.from(map.entries())
			.sort(([a], [b]) => a - b)
			.map(([nr, items]) => ({ nr, items }));
	});

	// KO-Rundenbezeichnungen (Viertelfinale/Halbfinale/Goldfinale/Bronzefinale) statt "Runde X" —
	// erleichtert das Auffinden der richtigen Begegnung. Im Satzsystem bleibt "Runde X".
	function roundLabel(nr: number): string {
		if (wettkampftag?.league_mode !== 2) {
			return `${$_('durchfuehrung.runde')} ${nr}`;
		}
		const maxRound = Math.max(...rounds().map((r) => r.nr));
		if (nr === maxRound) return $_('durchfuehrung.runde_goldfinale');
		if (nr === maxRound - 1) return $_('durchfuehrung.runde_bronzefinale');
		if (nr === maxRound - 2) return $_('durchfuehrung.runde_halbfinale');
		if (nr === maxRound - 3) return $_('durchfuehrung.runde_viertelfinale');
		return `${$_('durchfuehrung.runde')} ${nr}`;
	}

	// Nächste freischaltbare Runde im KO-Modus: höchste vollständig gescorte Runde,
	// deren Folgerunde noch leere Slots hat.
	const advanceBracketInfo = $derived(() => {
		if (!wettkampftag || wettkampftag.league_mode !== 2 || !spielplanExists) return null;
		const rs = rounds();
		let highestScored: number | null = null;
		for (const r of rs) {
			const allScored = r.items.every(
				(b) => b.match_home.matchpunkte !== null && b.match_away.matchpunkte !== null
			);
			if (allScored) highestScored = r.nr;
		}
		if (highestScored === null) return null;
		const nextRound = rs.find((r) => r.nr === highestScored + 1);
		if (!nextRound) return null;
		const hasEmptySlots = nextRound.items.some(
			(b) => b.match_home.mannschaft_id === null || b.match_away.mannschaft_id === null
		);
		if (!hasEmptySlots) return null;
		const currentRound = rs.find((r) => r.nr === highestScored);
		const pendingStechen = !!currentRound?.items.some(
			(b) => b.match_home.stechen_ausstehend || b.match_away.stechen_ausstehend
		);
		return { nextRoundNr: highestScored + 1, pendingStechen };
	});

	// ── lifecycle ─────────────────────────────────────────────────────────────

	onMount(async () => {
		if (!auth.initialized) return;
		await loadAll();
	});

	$effect(() => {
		if (auth.initialized) loadAll();
	});

	async function loadAll() {
		loading = true;
		appTokenLoaded = false;
		try {
			const [wt, beg] = await Promise.all([
				wettkampfApi.getWettkampftag(auth.accessToken!, wettkampftagId),
				wettkampfApi.getSpielplan(auth.accessToken!, wettkampftagId)
			]);
			wettkampftag = wt;
			begegnungen = beg;

			const [va, tab] = await Promise.all([
				wettkampfApi.getVeranstaltung(auth.accessToken!, wt.event_id),
				wettkampfApi.getTabelle(auth.accessToken!, wt.event_id, wt.day_number)
			]);
			veranstaltung = va;
			tabelle = tab;
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
		if (canManage && canManageToken) loadAppToken();
	}

	// ── drag & drop ───────────────────────────────────────────────────────────

	function onDragStart(idx: number) {
		dragSourceIdx = idx;
	}

	function onDragOver(e: DragEvent, idx: number) {
		e.preventDefault();
		dragOverIdx = idx;
	}

	function onDrop(idx: number) {
		if (dragSourceIdx === null || dragSourceIdx === idx) {
			dragSourceIdx = null;
			dragOverIdx = null;
			return;
		}
		const arr = [...tabelle];
		const [moved] = arr.splice(dragSourceIdx, 1);
		arr.splice(idx, 0, moved);
		tabelle = arr;
		dragSourceIdx = null;
		dragOverIdx = null;
	}

	function onDragEnd() {
		dragSourceIdx = null;
		dragOverIdx = null;
	}

	async function saveStartaufstellung() {
		if (!veranstaltung) return;
		savingStartaufstellung = true;
		startaufstellungSaved = false;
		try {
			tabelle = await wettkampfApi.setStartaufstellung(
				auth.accessToken!,
				veranstaltung.id,
				tabelle.map((e) => e.mannschaft_id)
			);
			startaufstellungSaved = true;
			setTimeout(() => (startaufstellungSaved = false), 3000);
		} catch (e) {
			toastFromError(e);
		} finally {
			savingStartaufstellung = false;
		}
	}

	// ── spielplan ─────────────────────────────────────────────────────────────

	async function createSpielplan() {
		creatingSpielplan = true;
		try {
			begegnungen = await wettkampfApi.createSpielplan(auth.accessToken!, wettkampftagId);
		} catch (e: unknown) {
			toastFromError(e);
		} finally {
			creatingSpielplan = false;
		}
	}

	async function deleteSpielplan() {
		if (!veranstaltung) return;
		deletingSpielplan = true;
		try {
			await wettkampfApi.deleteSpielplan(auth.accessToken!, wettkampftagId);
			begegnungen = [];
			confirmDeleteSpielplan = false;
			tabelle = await wettkampfApi.getTabelle(
				auth.accessToken!,
				veranstaltung.id,
				wettkampftag?.day_number
			);
		} catch (e) {
			toastFromError(e);
			confirmDeleteSpielplan = false;
		} finally {
			deletingSpielplan = false;
		}
	}

	async function advanceBracket() {
		const info = advanceBracketInfo();
		if (!info) return;
		advancingBracket = true;
		try {
			await wettkampfApi.advanceBracket(auth.accessToken!, wettkampftagId);
			begegnungen = await wettkampfApi.getSpielplan(auth.accessToken!, wettkampftagId);
			toasts.success(
				$_('durchfuehrung.bracket_advanced_success', { values: { nr: info.nextRoundNr } })
			);
		} catch (e) {
			toastFromError(e);
		} finally {
			advancingBracket = false;
		}
	}
</script>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('durchfuehrung.nav'), href: '/durchfuehrung' },
			{ label: wettkampftag ? `${wettkampftag.event_name} — Tag ${wettkampftag.day_number}` : '…' }
		]}
	/>

	<div class="d-flex align-items-center gap-2 mb-4 flex-wrap">
		<h1 class="h4 mb-0">
			{$_('durchfuehrung.title')}
			{#if wettkampftag}
				— Tag {wettkampftag.day_number}
				{#if wettkampftag.date}
					<span class="text-muted fw-normal fs-6 ms-1">({wettkampftag.date})</span>
				{/if}
			{/if}
		</h1>
		{#if wettkampftag}
			<span class="text-muted small">{wettkampftag.event_name}</span>
		{/if}
		{#if veranstaltung}
			{@const va = veranstaltung}
			<Button
				color="outline-primary"
				size="sm"
				class="ms-auto"
				onclick={() =>
					window.open(`/beamer/${va.id}?liga=${encodeURIComponent(va.league_name)}`, '_blank')}
			>
				<Icon name="display" class="me-1" />{$_('durchfuehrung.beamer_btn')}
			</Button>
		{/if}
	</div>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<!-- ── Tabelle / Startaufstellung ───────────────────────────────────── -->
		{#if spielplanExists}
			<LigaTabelle
				veranstaltungId={veranstaltung?.id ?? 0}
				token={auth.accessToken!}
				{wettkampftagId}
				canManageVorteil={canManageVorteil()}
			/>
		{:else}
			<Card class="mb-4 shadow-sm border-0">
				<CardHeader class="bg-transparent d-flex justify-content-between align-items-center">
					<span class="fw-semibold">{$_('durchfuehrung.startaufstellung')}</span>
					{#if canManageSpielplan}
						<div class="d-flex gap-2 align-items-center">
							{#if startaufstellungSaved}
								<span class="text-success small"
									><Icon name="check-circle" class="me-1" />{$_(
										'durchfuehrung.startaufstellung_saved'
									)}</span
								>
							{/if}
							<Button
								color="success"
								size="sm"
								onclick={saveStartaufstellung}
								disabled={savingStartaufstellung}
							>
								{#if savingStartaufstellung}<Spinner size="sm" class="me-1" />{/if}
								<Icon name="floppy" class="me-1" />{$_('durchfuehrung.startaufstellung_save')}
							</Button>
						</div>
					{/if}
				</CardHeader>
				<CardBody class="p-0">
					{#if tabelle.length === 0}
						<p class="text-muted text-center py-4 mb-0">{$_('datatable.empty')}</p>
					{:else}
						{#if canManageSpielplan}
							<p class="text-muted small px-3 pt-3 mb-0">
								{$_('durchfuehrung.startaufstellung_hint')}
							</p>
						{/if}
						<div class="table-responsive">
							<table class="table table-striped table-hover align-middle mb-0">
								<thead class="table-light">
									<tr>
										{#if canManageSpielplan}<th style="width:36px"></th>{/if}
										<th style="width:50px">{$_('durchfuehrung.tabelle_pos')}</th>
										<th>{$_('durchfuehrung.tabelle_mannschaft')}</th>
										<th class="text-end">{$_('durchfuehrung.tabelle_mp')}</th>
										<th class="text-end">{$_('durchfuehrung.tabelle_sp')}</th>
									</tr>
								</thead>
								<tbody>
									{#each tabelle as eintrag, i (eintrag.mannschaft_id)}
										<tr
											class={dragOverIdx === i && dragSourceIdx !== i ? 'table-info' : ''}
											draggable={canManageSpielplan}
											ondragstart={() => onDragStart(i)}
											ondragover={(e) => onDragOver(e, i)}
											ondrop={() => onDrop(i)}
											ondragend={onDragEnd}
											style={canManageSpielplan ? 'cursor:grab' : ''}
										>
											{#if canManageSpielplan}
												<td class="text-muted ps-3"><Icon name="grip-vertical" /></td>
											{/if}
											<td class="fw-bold">{i + 1}</td>
											<td>{eintrag.mannschaft_name}</td>
											<td class="text-end text-nowrap">
												{eintrag.matchpunkte}
												<span class="text-muted small ms-1"
													>({eintrag.matchpunkte}:{eintrag.matchpunkte_neg})</span
												>
											</td>
											<td class="text-end">
												{eintrag.satzpunkte_netto >= 0
													? '+' + eintrag.satzpunkte_netto
													: eintrag.satzpunkte_netto}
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

		<!-- ── Spielplan ────────────────────────────────────────────────────── -->
		<Card class="shadow-sm border-0">
			<CardHeader
				class="bg-transparent d-flex justify-content-between align-items-center flex-wrap gap-2"
			>
				<span class="fw-semibold">
					{$_('durchfuehrung.spielplan')}
					{#if veranstaltung?.has_custom_schedule}
						<Badge color="warning" class="ms-2" title={$_('spielplan_template.custom_badge_hint')}>
							{$_('spielplan_template.custom')}
						</Badge>
					{/if}
				</span>
				{#if canManageSpielplan}
					{#if spielplanExists}
						<Button
							color="outline-danger"
							size="sm"
							onclick={() => (confirmDeleteSpielplan = true)}
							disabled={deletingSpielplan}
						>
							{#if deletingSpielplan}<Spinner size="sm" class="me-1" />{/if}
							<Icon name="trash" class="me-1" />{$_('durchfuehrung.spielplan_delete')}
						</Button>
					{:else}
						<Button
							color="success"
							size="sm"
							onclick={createSpielplan}
							disabled={creatingSpielplan}
						>
							{#if creatingSpielplan}
								<Spinner size="sm" class="me-1" />
								{$_('durchfuehrung.spielplan_creating')}
							{:else}
								<Icon name="plus-lg" class="me-1" />{$_('durchfuehrung.spielplan_create')}
							{/if}
						</Button>
					{/if}
				{/if}
				{#if canAdvanceBracket() && advanceBracketInfo()}
					<Button
						color="primary"
						size="sm"
						onclick={advanceBracket}
						disabled={advancingBracket || advanceBracketInfo()?.pendingStechen}
						title={advanceBracketInfo()?.pendingStechen
							? $_('durchfuehrung.bracket_advance_pending_stechen')
							: undefined}
					>
						{#if advancingBracket}
							<Spinner size="sm" class="me-1" />
							{$_('durchfuehrung.bracket_advance_loading')}
						{:else}
							<Icon name="unlock" class="me-1" />{$_('durchfuehrung.bracket_advance')}
						{/if}
					</Button>
				{/if}
			</CardHeader>
			<CardBody>
				{#if !spielplanExists}
					<p class="text-muted mb-0">{$_('durchfuehrung.spielplan_empty')}</p>
				{:else}
					{#each rounds() as round (round.nr)}
						<div class="mb-4">
							<h6 class="text-muted mb-2">
								<Icon name="arrow-right-circle" class="me-1" />
								{roundLabel(round.nr)}
							</h6>
							<div class="table-responsive">
								<table class="table table-hover align-middle mb-0 border rounded">
									<tbody>
										{#each round.items as beg (beg.begegnung)}
											<tr>
												<td style="width:36px" class="text-muted ps-3">
													<small>#{beg.begegnung}</small>
												</td>
												<td class="text-end fw-semibold">
													{beg.match_home.mannschaft_name ?? '—'}
												</td>
												<td class="text-center" style="width:120px">
													{#if beg.match_home.satzpunkte !== null && beg.match_away.satzpunkte !== null}
														<span
															class="badge {beg.match_home.matchpunkte === 2
																? 'bg-success'
																: beg.match_home.matchpunkte === 0
																	? 'bg-danger'
																	: 'bg-secondary'} me-1"
														>
															{beg.match_home.satzpunkte}
														</span>
														<span class="text-muted">:</span>
														<span
															class="badge {beg.match_away.matchpunkte === 2
																? 'bg-success'
																: beg.match_away.matchpunkte === 0
																	? 'bg-danger'
																	: 'bg-secondary'} ms-1"
														>
															{beg.match_away.satzpunkte}
														</span>
													{:else}
														<span class="text-muted">— : —</span>
													{/if}
												</td>
												<td class="fw-semibold">
													{beg.match_away.mannschaft_name ?? '—'}
												</td>
												{#if canEnterResults}
													<td class="text-end pe-3">
														<Button
															color="outline-primary"
															size="sm"
															href="/durchfuehrung/{wettkampftagId}/schusszettel/{beg.match_home
																.id}"
														>
															<Icon name="pencil-square" class="me-1" />{$_(
																'durchfuehrung.schusszettel'
															)}
														</Button>
													</td>
												{/if}
											</tr>
										{/each}
									</tbody>
								</table>
							</div>
						</div>
					{/each}
				{/if}
			</CardBody>
		</Card>

		<!-- ── Druckdaten ──────────────────────────────────────────────────── -->
		<Card class="shadow-sm border-0 mt-4">
			<CardHeader class="bg-transparent">
				<span class="fw-semibold">{$_('durchfuehrung.druckdaten')}</span>
			</CardHeader>
			<CardBody>
				<div class="d-flex flex-wrap gap-2 mb-3">
					<Button
						color="outline-primary"
						size="sm"
						onclick={() => (druckModalDokumentTyp = 'schusszettel')}
					>
						<Icon name="file-earmark-ruled" class="me-1" />
						{$_('durchfuehrung.dok_schusszettel')}
					</Button>
					<Button
						color="outline-primary"
						size="sm"
						onclick={() => (druckModalDokumentTyp = 'setzliste')}
					>
						<Icon name="table" class="me-1" />
						{$_('durchfuehrung.dok_setzliste')}
					</Button>
					<Button
						color="outline-primary"
						size="sm"
						onclick={() => (druckModalDokumentTyp = 'bogenkontrollliste')}
					>
						<Icon name="clipboard-check" class="me-1" />
						{$_('durchfuehrung.dok_bogenkontrollliste')}
					</Button>
					<Button
						color="outline-primary"
						size="sm"
						onclick={() => (druckModalDokumentTyp = 'meldezettel')}
					>
						<Icon name="card-text" class="me-1" />
						{$_('durchfuehrung.dok_meldezettel')}
					</Button>
					<Button
						color="outline-primary"
						size="sm"
						onclick={() => (druckModalDokumentTyp = 'lizenzen')}
					>
						<Icon name="patch-check" class="me-1" />
						{$_('durchfuehrung.dok_lizenzen')}
					</Button>
					<Button
						color="outline-primary"
						size="sm"
						onclick={() => (druckModalDokumentTyp = 'rueckennummern')}
					>
						<Icon name="tag" class="me-1" />
						{$_('durchfuehrung.dok_rueckennummern')}
					</Button>
					{#if canPrintUrkunden}
						<Button
							color="outline-primary"
							size="sm"
							onclick={() => (druckModalDokumentTyp = 'urkunde')}
						>
							<Icon name="award" class="me-1" />
							{$_('durchfuehrung.dok_urkunde')}
						</Button>
					{/if}
					{#if canPrintMannschaftsschilder}
						<Button
							color="outline-primary"
							size="sm"
							onclick={() => (druckModalDokumentTyp = 'mannschaftsschild')}
						>
							<Icon name="card-heading" class="me-1" />
							{$_('durchfuehrung.dok_mannschaftsschild')}
						</Button>
					{/if}
					{#if canPrintMannschaftsschilder}
						<Button
							color="outline-primary"
							size="sm"
							onclick={() => (druckModalDokumentTyp = 'aushang')}
						>
							<Icon name="qr-code" class="me-1" />
							{$_('durchfuehrung.dok_aushang')}
						</Button>
					{/if}
					{#if veranstaltung?.league_mode === 2}
						<Button
							color="outline-primary"
							size="sm"
							onclick={() => (druckModalDokumentTyp = 'finalbaum')}
						>
							<Icon name="diagram-2" class="me-1" />
							{$_('durchfuehrung.dok_finalbaum')}
						</Button>
					{/if}
				</div>
			</CardBody>
		</Card>
		<!-- ── Nachmeldung ────────────────────────────────────────────────────── -->
		{#if canNachmelden() && veranstaltung}
			<Card class="shadow-sm border-0 mt-4">
				<CardHeader class="bg-transparent">
					<span class="fw-semibold"><Icon name="person-plus" class="me-2" />Nachmeldung</span>
				</CardHeader>
				<CardBody>
					<p class="text-muted small mb-3">
						Schützen, die am Wettkampftag kurzfristig gemeldet werden, können hier einer Mannschaft
						hinzugefügt werden. Danach die Lizenzen- und Rückennummern-PDF neu herunterladen.
					</p>
					<Button color="success" size="sm" onclick={() => (nachmeldungOpen = true)}>
						<Icon name="person-plus" class="me-1" />Schütze nachmelden
					</Button>
				</CardBody>
			</Card>
		{/if}

		<!-- ── App-Zugangscode ──────────────────────────────────────────────── -->
		{#if canManage && canManageToken}
			<Card class="shadow-sm border-0 mt-4">
				<CardHeader class="bg-transparent">
					<span class="fw-semibold"
						><Icon name="phone" class="me-2" />{$_('durchfuehrung.app_zugangscode')}</span
					>
				</CardHeader>
				<CardBody>
					{#if appTokenLoading}
						<div class="text-center py-3"><Spinner size="sm" /></div>
					{:else if appTokenLoaded}
						{#if appToken}
							<div class="d-flex align-items-center gap-3 mb-3 flex-wrap">
								<span
									class="font-monospace fw-bold fs-3 letter-spacing-wide border rounded px-3 py-2 bg-body-tertiary user-select-all"
									style="letter-spacing: 0.25em;"
								>
									{appToken.code}
								</span>
								<div class="text-muted small">
									{#if appToken.is_valid}
										<Icon name="check-circle-fill" class="text-success me-1" />
										{$_('durchfuehrung.app_zugangscode_valid_until', {
											values: { date: new Date(appToken.expires_at).toLocaleString('de-DE') }
										})}
									{:else}
										<Icon name="x-circle-fill" class="text-danger me-1" />
										{$_('durchfuehrung.app_zugangscode_expired')}
									{/if}
								</div>
							</div>
							{#if appToken.app_link}
								<div
									class="d-flex align-items-start gap-2 mb-3 p-2 bg-body-tertiary rounded border"
								>
									<Icon name="qr-code" class="text-primary mt-1 flex-shrink-0" />
									<div class="small text-break">
										<div class="fw-semibold text-muted mb-1">
											{$_('durchfuehrung.app_zugangscode_qr_link')}
										</div>
										<span class="font-monospace">{appToken.app_link}</span>
									</div>
								</div>
							{:else}
								<div class="d-flex align-items-center gap-2 mb-3 text-muted small">
									<Icon name="qr-code" />
									{$_('durchfuehrung.app_zugangscode_qr_none')}
								</div>
							{/if}
							<div class="d-flex gap-2 flex-wrap">
								<Button
									color="outline-warning"
									size="sm"
									onclick={generateAppToken}
									disabled={generatingToken || deletingToken}
								>
									{#if generatingToken}<Spinner size="sm" class="me-1" />{/if}
									<Icon name="arrow-repeat" class="me-1" />{$_(
										'durchfuehrung.app_zugangscode_regenerate'
									)}
								</Button>
								<Button
									color="outline-danger"
									size="sm"
									onclick={deleteAppToken}
									disabled={deletingToken || generatingToken}
								>
									{#if deletingToken}<Spinner size="sm" class="me-1" />{/if}
									<Icon name="trash" class="me-1" />{$_('durchfuehrung.app_zugangscode_delete')}
								</Button>
							</div>
						{:else}
							<p class="text-muted mb-3">{$_('durchfuehrung.app_zugangscode_none')}</p>
							<p class="text-muted small mb-3">{$_('durchfuehrung.app_zugangscode_hint')}</p>
							<Button
								color="success"
								size="sm"
								onclick={generateAppToken}
								disabled={generatingToken}
							>
								{#if generatingToken}<Spinner size="sm" class="me-1" />{/if}
								<Icon name="plus-lg" class="me-1" />{$_('durchfuehrung.app_zugangscode_generate')}
							</Button>
						{/if}
					{/if}
				</CardBody>
			</Card>
		{/if}
	{/if}
</Container>

<ConfirmModal
	open={confirmDeleteSpielplan}
	title={$_('durchfuehrung.confirm_delete_spielplan_title')}
	message={$_('durchfuehrung.confirm_delete_spielplan')}
	loading={deletingSpielplan}
	onConfirm={deleteSpielplan}
	onCancel={() => (confirmDeleteSpielplan = false)}
/>

{#if veranstaltung}
	<NachmeldungModal
		open={nachmeldungOpen}
		veranstaltungId={veranstaltung.id}
		onClose={() => (nachmeldungOpen = false)}
		onSuccess={() => (nachmeldungOpen = false)}
	/>
{/if}

{#if druckModalDokumentTyp && veranstaltung}
	<DruckModal
		open={true}
		dokumentTyp={druckModalDokumentTyp}
		scope={druckModalDokumentTyp === 'mannschaftsschild' || druckModalDokumentTyp === 'finalbaum'
			? { type: 'veranstaltung', id: veranstaltung.id }
			: { type: 'wettkampftag', id: wettkampftagId }}
		filename="{druckModalDokumentTyp}.pdf"
		onClose={() => (druckModalDokumentTyp = null)}
	/>
{/if}
