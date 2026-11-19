<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount, onDestroy } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import {
		wettkampfApi,
		type Veranstaltung,
		type Wettkampftag,
		type WettkampftagVerbindungen,
		type WettkampftagVerbindung,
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
		CardHeader,
		Table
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

	// ── app-verbindungen ─────────────────────────────────────────────────────

	let verbindungen = $state<WettkampftagVerbindungen | null>(null);
	let verbindungenLoaded = $state(false);
	let verbindungenLoading = $state(false);
	let generatingPin = $state(false);
	let revokingPin = $state(false);
	let disconnecting = $state(false);
	let confirmDisconnect = $state<WettkampftagVerbindung | null>(null);
	let confirmDisconnectAll = $state(false);
	let now = $state(Date.now());
	let pollTimer: ReturnType<typeof setInterval> | null = null;

	const hasOpenPin = $derived(!!verbindungen?.pin);

	async function loadVerbindungen(silent = false) {
		if (!silent) verbindungenLoading = true;
		try {
			verbindungen = await wettkampfApi.getWettkampftagVerbindungen(
				auth.accessToken!,
				wettkampftagId
			);
		} catch {
			// 404 = weder PIN noch Verbindungen → Leerzustand
			verbindungen = null;
		} finally {
			verbindungenLoaded = true;
			verbindungenLoading = false;
			now = Date.now();
		}
	}

	// Solange ein PIN offen ist, alle 15 s neu laden — der PIN verschwindet nach der Einlösung
	$effect(() => {
		if (hasOpenPin) {
			pollTimer = setInterval(() => loadVerbindungen(true), 15000);
			return () => {
				if (pollTimer) clearInterval(pollTimer);
				pollTimer = null;
			};
		}
	});

	onDestroy(() => {
		if (pollTimer) clearInterval(pollTimer);
	});

	async function generatePin() {
		generatingPin = true;
		try {
			await wettkampfApi.generateWettkampftagPin(auth.accessToken!, wettkampftagId);
			await loadVerbindungen(true);
		} catch (e) {
			toastFromError(e);
		} finally {
			generatingPin = false;
		}
	}

	async function revokePin() {
		revokingPin = true;
		try {
			await wettkampfApi.deleteWettkampftagPin(auth.accessToken!, wettkampftagId);
			await loadVerbindungen(true);
		} catch (e) {
			toastFromError(e);
		} finally {
			revokingPin = false;
		}
	}

	async function disconnectOne() {
		if (!confirmDisconnect) return;
		disconnecting = true;
		try {
			await wettkampfApi.trenneVerbindung(auth.accessToken!, wettkampftagId, confirmDisconnect.id);
			confirmDisconnect = null;
			await loadVerbindungen(true);
		} catch (e) {
			toastFromError(e);
		} finally {
			disconnecting = false;
		}
	}

	async function disconnectAll() {
		disconnecting = true;
		try {
			await wettkampfApi.trenneAlleVerbindungen(auth.accessToken!, wettkampftagId);
			confirmDisconnectAll = false;
			await loadVerbindungen(true);
		} catch (e) {
			toastFromError(e);
		} finally {
			disconnecting = false;
		}
	}

	function formatTime(iso: string): string {
		return new Date(iso).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
	}

	function formatRelative(iso: string | null): string {
		if (!iso) return '—';
		const minutes = Math.max(0, Math.floor((now - new Date(iso).getTime()) / 60000));
		if (minutes < 1) return $_('durchfuehrung.app_verbindungen_ago_now');
		if (minutes < 60)
			return $_('durchfuehrung.app_verbindungen_ago_min', { values: { n: minutes } });
		const hours = Math.floor(minutes / 60);
		if (hours < 24) return $_('durchfuehrung.app_verbindungen_ago_hours', { values: { n: hours } });
		return $_('durchfuehrung.app_verbindungen_ago_days', {
			values: { n: Math.floor(hours / 24) }
		});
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
			if (!map.has(b.number)) map.set(b.number, []);
			map.get(b.number)!.push(b);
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
				(b) => b.match_home.match_points !== null && b.match_away.match_points !== null
			);
			if (allScored) highestScored = r.nr;
		}
		if (highestScored === null) return null;
		const nextRound = rs.find((r) => r.nr === highestScored + 1);
		if (!nextRound) return null;
		const hasEmptySlots = nextRound.items.some(
			(b) => b.match_home.team_id === null || b.match_away.team_id === null
		);
		if (!hasEmptySlots) return null;
		const currentRound = rs.find((r) => r.nr === highestScored);
		const pendingStechen = !!currentRound?.items.some(
			(b) => b.match_home.shoot_off_pending || b.match_away.shoot_off_pending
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
		verbindungenLoaded = false;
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
		if (canManage && canManageToken) loadVerbindungen();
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
				tabelle.map((e) => e.team_id)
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
									{#each tabelle as eintrag, i (eintrag.team_id)}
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
											<td>{eintrag.team_name}</td>
											<td class="text-end text-nowrap">
												{eintrag.match_points}
												<span class="text-muted small ms-1"
													>({eintrag.match_points}:{eintrag.match_points_neg})</span
												>
											</td>
											<td class="text-end">
												{eintrag.set_points_net >= 0
													? '+' + eintrag.set_points_net
													: eintrag.set_points_net}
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
										{#each round.items as beg (beg.pairing)}
											<tr>
												<td style="width:36px" class="text-muted ps-3">
													<small>#{beg.pairing}</small>
												</td>
												<td class="text-end fw-semibold">
													{beg.match_home.team_name ?? '—'}
												</td>
												<td class="text-center" style="width:120px">
													{#if beg.match_home.set_points !== null && beg.match_away.set_points !== null}
														<span
															class="badge {beg.match_home.match_points === 2
																? 'bg-success'
																: beg.match_home.match_points === 0
																	? 'bg-danger'
																	: 'bg-secondary'} me-1"
														>
															{beg.match_home.set_points}
														</span>
														<span class="text-muted">:</span>
														<span
															class="badge {beg.match_away.match_points === 2
																? 'bg-success'
																: beg.match_away.match_points === 0
																	? 'bg-danger'
																	: 'bg-secondary'} ms-1"
														>
															{beg.match_away.set_points}
														</span>
													{:else}
														<span class="text-muted">— : —</span>
													{/if}
												</td>
												<td class="fw-semibold">
													{beg.match_away.team_name ?? '—'}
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

		<!-- ── App-Verbindungen ─────────────────────────────────────────────── -->
		{#if canManage && canManageToken}
			<Card class="shadow-sm border-0 mt-4">
				<CardHeader class="bg-transparent">
					<span class="fw-semibold"
						><Icon name="phone" class="me-2" />{$_('durchfuehrung.app_verbindungen')}</span
					>
				</CardHeader>
				<CardBody>
					{#if verbindungenLoading}
						<div class="text-center py-3"><Spinner size="sm" /></div>
					{:else if verbindungenLoaded}
						{#if verbindungen?.pin}
							<div class="d-flex align-items-center gap-3 mb-2 flex-wrap">
								<span
									class="font-monospace fw-bold fs-3 border rounded px-3 py-2 bg-body-tertiary user-select-all"
									style="letter-spacing: 0.25em;"
								>
									{verbindungen.pin.code}
								</span>
								<div class="text-muted small">
									{#if verbindungen.pin.is_valid}
										<Icon name="check-circle-fill" class="text-success me-1" />
										{$_('durchfuehrung.app_verbindungen_pin_valid_until', {
											values: { time: formatTime(verbindungen.pin.valid_until) }
										})}
									{:else}
										<Icon name="x-circle-fill" class="text-danger me-1" />
										{$_('durchfuehrung.app_verbindungen_pin_expired')}
									{/if}
								</div>
							</div>
							<p class="text-muted small mb-3">{$_('durchfuehrung.app_verbindungen_pin_hint')}</p>
						{:else}
							<p class="text-muted mb-3">{$_('durchfuehrung.app_verbindungen_pin_none')}</p>
						{/if}
						<div class="d-flex gap-2 flex-wrap mb-4">
							<Button
								color="success"
								size="sm"
								onclick={generatePin}
								disabled={generatingPin || revokingPin}
							>
								{#if generatingPin}<Spinner size="sm" class="me-1" />{/if}
								<Icon name="plus-lg" class="me-1" />{$_(
									'durchfuehrung.app_verbindungen_pin_generate'
								)}
							</Button>
							{#if verbindungen?.pin}
								<Button
									color="outline-danger"
									size="sm"
									onclick={revokePin}
									disabled={revokingPin || generatingPin}
								>
									{#if revokingPin}<Spinner size="sm" class="me-1" />{/if}
									<Icon name="x-lg" class="me-1" />{$_('durchfuehrung.app_verbindungen_pin_revoke')}
								</Button>
							{/if}
						</div>

						{#if verbindungen && verbindungen.connections.length > 0}
							<Table responsive striped hover class="align-middle mb-3">
								<thead>
									<tr>
										<th>{$_('durchfuehrung.app_verbindungen_col_device')}</th>
										<th>{$_('durchfuehrung.app_verbindungen_col_connected')}</th>
										<th>{$_('durchfuehrung.app_verbindungen_col_last_active')}</th>
										<th></th>
									</tr>
								</thead>
								<tbody>
									{#each verbindungen.connections as c (c.id)}
										<tr>
											<td>
												{c.device_name}
												<span class="text-muted small font-monospace ms-1">#{c.fingerprint}</span>
											</td>
											<td>{formatTime(c.connected_since)}</td>
											<td>{formatRelative(c.last_active)}</td>
											<td class="text-end">
												<Button
													color="danger"
													size="sm"
													onclick={() => (confirmDisconnect = c)}
													disabled={disconnecting}
												>
													<Icon name="trash" class="me-1" />{$_(
														'durchfuehrung.app_verbindungen_disconnect'
													)}
												</Button>
											</td>
										</tr>
									{/each}
								</tbody>
							</Table>
							{#if verbindungen.connections.length >= 2}
								<Button
									color="outline-danger"
									size="sm"
									class="mb-3"
									onclick={() => (confirmDisconnectAll = true)}
									disabled={disconnecting}
								>
									<Icon name="trash" class="me-1" />{$_(
										'durchfuehrung.app_verbindungen_disconnect_all'
									)}
								</Button>
							{/if}
						{:else}
							<p class="text-muted mb-3">{$_('durchfuehrung.app_verbindungen_none')}</p>
						{/if}

						{#if verbindungen?.app_link}
							<div class="d-flex align-items-start gap-2 p-2 bg-body-tertiary rounded border">
								<Icon name="qr-code" class="text-primary mt-1 flex-shrink-0" />
								<div class="small text-break">
									<div class="fw-semibold text-muted mb-1">
										{$_('durchfuehrung.app_verbindungen_qr_link')}
									</div>
									<span class="font-monospace">{verbindungen.app_link}</span>
								</div>
							</div>
						{:else}
							<div class="d-flex align-items-center gap-2 text-muted small">
								<Icon name="qr-code" />
								{$_('durchfuehrung.app_verbindungen_qr_none')}
							</div>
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

<ConfirmModal
	open={!!confirmDisconnect}
	title={$_('durchfuehrung.app_verbindungen_confirm_title')}
	message={$_('durchfuehrung.app_verbindungen_confirm_one', {
		values: { name: confirmDisconnect?.device_name ?? '' }
	})}
	confirmLabel={$_('durchfuehrung.app_verbindungen_disconnect')}
	loading={disconnecting}
	onConfirm={disconnectOne}
	onCancel={() => (confirmDisconnect = null)}
/>

<ConfirmModal
	open={confirmDisconnectAll}
	title={$_('durchfuehrung.app_verbindungen_confirm_all_title')}
	message={$_('durchfuehrung.app_verbindungen_confirm_all', {
		values: { count: verbindungen?.connections.length ?? 0 }
	})}
	confirmLabel={$_('durchfuehrung.app_verbindungen_disconnect_all')}
	loading={disconnecting}
	onConfirm={disconnectAll}
	onCancel={() => (confirmDisconnectAll = false)}
/>
