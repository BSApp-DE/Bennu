<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import {
		publicApi,
		type PublicMannschaft,
		type PublicVeranstaltung,
		type PublicWettkampftag,
		type SchuetzeSchnitt,
		type SchuetzePfeile,
		type SchuetzePfeilwerteMatch
	} from '$lib/api/public';
	import { Spinner, Alert } from '@sveltestrap/sveltestrap';

	interface Props {
		ligaId: number;
	}
	let { ligaId }: Props = $props();

	let veranstaltungen = $state<PublicVeranstaltung[]>([]);
	let wettkampftage = $state<PublicWettkampftag[]>([]);
	let mannschaften = $state<PublicMannschaft[]>([]);
	let schnitte = $state<SchuetzeSchnitt[]>([]);
	let pfeile = $state<SchuetzePfeile[]>([]);
	let pfeilwerte = $state<SchuetzePfeilwerteMatch[]>([]);
	let selectedVaId = $state<number | null>(null);
	let selectedMannschaftId = $state<number | null>(null);
	let selectedPfeilwerteTagId = $state<number | null>(null);
	let loadingVa = $state(true);
	let loadingSammlung = $state(false);
	let loadingPfeilwerte = $state(false);
	let error = $state('');

	const selectedVa = $derived(veranstaltungen.find((v) => v.id === selectedVaId) ?? null);
	const sportjahre = $derived(
		[...new Set(veranstaltungen.map((v) => v.sportjahr))].sort((a, b) => b - a)
	);

	onMount(async () => {
		loadingVa = true;
		try {
			const va = await publicApi.listVeranstaltungen(ligaId);
			veranstaltungen = va;
			if (!va.length) return;
			const laufend = va.find((v) => v.phase === 2);
			const startVa = laufend ?? va[0];
			selectedVaId = startVa.id;
			await loadForVeranstaltung(startVa.id);
		} catch {
			error = $_('statistiken.error_load');
		} finally {
			loadingVa = false;
		}
	});

	async function loadForVeranstaltung(vaId: number) {
		const [wt, ms] = await Promise.all([
			publicApi.listWettkampftage(vaId),
			publicApi.listMannschaften(vaId)
		]);
		wettkampftage = wt;
		mannschaften = ms;
		schnitte = [];
		pfeile = [];
		pfeilwerte = [];
		if (ms.length > 0) {
			selectedMannschaftId = ms[0].id;
			const tagId = wt.length > 0 ? wt[0].id : null;
			selectedPfeilwerteTagId = tagId;
			await Promise.all([
				loadSammlung(vaId, ms[0].id),
				tagId ? loadPfeilwerte(vaId, ms[0].id, tagId) : Promise.resolve()
			]);
		} else {
			selectedMannschaftId = null;
			selectedPfeilwerteTagId = null;
		}
	}

	async function loadSammlung(vaId: number, mannschaftId: number) {
		loadingSammlung = true;
		error = '';
		try {
			[schnitte, pfeile] = await Promise.all([
				publicApi.getStatistikSchnitte(vaId, mannschaftId),
				publicApi.getStatistikPfeile(vaId, mannschaftId)
			]);
		} catch {
			error = $_('statistiken.error_load');
		} finally {
			loadingSammlung = false;
		}
	}

	async function loadPfeilwerte(vaId: number, mannschaftId: number, tagId: number) {
		loadingPfeilwerte = true;
		try {
			pfeilwerte = await publicApi.getStatistikPfeilwerte(vaId, mannschaftId, tagId);
		} catch {
			pfeilwerte = [];
		} finally {
			loadingPfeilwerte = false;
		}
	}

	async function onSportjahrChange(e: Event) {
		const sj = Number((e.target as HTMLSelectElement).value);
		const va = veranstaltungen.find((v) => v.sportjahr === sj);
		if (!va || va.id === selectedVaId) return;
		selectedVaId = va.id;
		loadingVa = true;
		try {
			await loadForVeranstaltung(va.id);
		} catch {
			error = $_('statistiken.error_load');
		} finally {
			loadingVa = false;
		}
	}

	async function onMannschaftChange(e: Event) {
		const id = Number((e.target as HTMLSelectElement).value);
		if (!id || !selectedVaId || id === selectedMannschaftId) return;
		selectedMannschaftId = id;
		await Promise.all([
			loadSammlung(selectedVaId, id),
			selectedPfeilwerteTagId
				? loadPfeilwerte(selectedVaId, id, selectedPfeilwerteTagId)
				: Promise.resolve()
		]);
	}

	async function selectPfeilwerteTag(tagId: number) {
		if (!selectedVaId || !selectedMannschaftId || tagId === selectedPfeilwerteTagId) return;
		selectedPfeilwerteTagId = tagId;
		await loadPfeilwerte(selectedVaId, selectedMannschaftId, tagId);
	}

	function fmt(n: number | null): string {
		return n !== null ? n.toFixed(2) : '–';
	}

	function val(n: number | null): string {
		return n !== null ? String(n) : '–';
	}
</script>

{#if error}
	<Alert color="danger">{error}</Alert>
{/if}

{#if loadingVa}
	<div class="text-center py-5"><Spinner /></div>
{:else if veranstaltungen.length === 0}
	<p class="text-muted text-center py-5">{$_('statistiken.no_veranstaltung')}</p>
{:else}
	<!-- Filter-Zeile -->
	<div class="d-flex flex-wrap gap-3 align-items-end mb-4">
		{#if sportjahre.length > 1}
			<div>
				<label class="form-label fw-semibold mb-1" for="stat-sj-select">
					{$_('statistiken.sportjahr_label')}
				</label>
				<select
					id="stat-sj-select"
					class="form-select form-select-sm"
					style="width:auto"
					value={selectedVa?.sportjahr ?? ''}
					onchange={onSportjahrChange}
				>
					{#each sportjahre as sj (sj)}
						<option value={sj}>{sj}/{sj + 1}</option>
					{/each}
				</select>
			</div>
		{:else if selectedVa}
			<span class="fw-semibold">{selectedVa.sportjahr}/{selectedVa.sportjahr + 1}</span>
		{/if}

		{#if mannschaften.length > 0}
			<div>
				<label class="form-label fw-semibold mb-1" for="stat-ms-select">
					{$_('statistiken.mannschaft_label')}
				</label>
				<select
					id="stat-ms-select"
					class="form-select form-select-sm"
					style="width:auto"
					value={selectedMannschaftId ?? ''}
					onchange={onMannschaftChange}
				>
					{#each mannschaften as m (m.id)}
						<option value={m.id}>{m.name}</option>
					{/each}
				</select>
			</div>
		{/if}
	</div>

	<!-- ── Pfeilpunkteschnitt ──────────────────────────────────────────────── -->
	<h6 class="fw-semibold mb-2">{$_('statistiken.section_schnitt')}</h6>
	{#if loadingSammlung}
		<div class="text-center py-4"><Spinner /></div>
	{:else if schnitte.length === 0}
		<p class="text-muted text-center py-3">{$_('statistiken.keine_statistiken')}</p>
	{:else}
		<div class="card shadow-sm border-0 mb-2">
			<div class="card-body p-0">
				<div class="table-responsive">
					<table class="table table-striped table-hover align-middle mb-0">
						<thead class="table-light">
							<tr>
								<th style="width:44px">{$_('statistiken.col_rueckennummer')}</th>
								<th>{$_('statistiken.col_name')}</th>
								{#each wettkampftage as wt (wt.id)}
									<th class="text-end schnitt-col">
										{$_('statistiken.col_tag', { values: { n: wt.tag } })}
									</th>
								{/each}
								<th class="text-end schnitt-col fw-bold">{$_('statistiken.col_saisonschnitt')}</th>
							</tr>
						</thead>
						<tbody>
							{#each schnitte as row (row.vereinsmitglied_id)}
								<tr>
									<td class="text-center text-muted small">{row.rueckennummer ?? '–'}</td>
									<td class="fw-semibold">{row.name}</td>
									{#each row.tag_schnitte as s}
										<td class="text-end">{fmt(s)}</td>
									{/each}
									<td class="text-end fw-bold">{fmt(row.saison_schnitt)}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			</div>
		</div>
		<p class="text-muted small mb-4">{$_('statistiken.hinweis_schnitt')}</p>
	{/if}

	<!-- ── Geschossene Pfeile ─────────────────────────────────────────────── -->
	<h6 class="fw-semibold mb-2 mt-2">{$_('statistiken.section_pfeile')}</h6>
	{#if loadingSammlung}
		<div class="text-center py-4"><Spinner /></div>
	{:else if pfeile.length === 0}
		<p class="text-muted text-center py-3">{$_('statistiken.keine_statistiken')}</p>
	{:else}
		<div class="card shadow-sm border-0 mb-2">
			<div class="card-body p-0">
				<div class="table-responsive">
					<table class="table table-striped table-hover align-middle mb-0">
						<thead class="table-light">
							<tr>
								<th style="width:44px">{$_('statistiken.col_rueckennummer')}</th>
								<th>{$_('statistiken.col_name')}</th>
								{#each wettkampftage as wt (wt.id)}
									<th class="text-end schnitt-col">
										{$_('statistiken.col_tag', { values: { n: wt.tag } })}
									</th>
								{/each}
								<th class="text-end schnitt-col fw-bold">{$_('statistiken.col_gesamt_pfeile')}</th>
							</tr>
						</thead>
						<tbody>
							{#each pfeile as row (row.vereinsmitglied_id)}
								<tr>
									<td class="text-center text-muted small">{row.rueckennummer ?? '–'}</td>
									<td class="fw-semibold">{row.name}</td>
									{#each row.tag_pfeile as p}
										<td class="text-end">{p > 0 ? p : '–'}</td>
									{/each}
									<td class="text-end fw-bold">{row.gesamt_pfeile}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			</div>
		</div>
		<p class="text-muted small mb-4">{$_('statistiken.hinweis_pfeile')}</p>
	{/if}

	<!-- ── Pfeilwerte pro Match ───────────────────────────────────────────── -->
	<h6 class="fw-semibold mb-2 mt-2">{$_('statistiken.section_pfeilwerte')}</h6>

	{#if wettkampftage.length > 0}
		<ul class="nav nav-pills flex-wrap gap-1 mb-3">
			{#each wettkampftage as wt (wt.id)}
				<li class="nav-item">
					<button
						type="button"
						class="nav-link"
						class:active={selectedPfeilwerteTagId === wt.id}
						onclick={() => selectPfeilwerteTag(wt.id)}
					>
						{$_('statistiken.col_tag', { values: { n: wt.tag } })}
					</button>
				</li>
			{/each}
		</ul>
	{/if}

	{#if loadingPfeilwerte}
		<div class="text-center py-4"><Spinner /></div>
	{:else if pfeilwerte.length === 0}
		<p class="text-muted text-center py-3">{$_('statistiken.keine_pfeilwerte')}</p>
	{:else}
		<div class="card shadow-sm border-0 mb-2">
			<div class="card-body p-0">
				<div class="table-responsive">
					<table class="table table-striped table-hover align-middle mb-0 pfeilwerte-table">
						<thead class="table-light">
							<tr>
								<th rowspan="2" style="width:44px">{$_('statistiken.col_rueckennummer')}</th>
								<th rowspan="2">{$_('statistiken.col_name')}</th>
								<th rowspan="2" class="text-center match-col">{$_('statistiken.col_match')}</th>
								{#each [1, 2, 3, 4, 5] as n}
									<th colspan="2" class="text-center satz-header border-start">
										{$_('statistiken.col_satz', { values: { n } })}
									</th>
								{/each}
								<th rowspan="2" class="text-end schnitt-col fw-bold">
									{$_('statistiken.col_schnitt_match')}
								</th>
							</tr>
							<tr>
								{#each [1, 2, 3, 4, 5] as satzIdx (satzIdx)}
									<th class="text-end pfeil-col border-start">{$_('statistiken.col_pfeil1')}</th>
									<th class="text-end pfeil-col">{$_('statistiken.col_pfeil2')}</th>
								{/each}
							</tr>
						</thead>
						<tbody>
							{#each pfeilwerte as row (`${row.vereinsmitglied_id}-${row.match_nr}`)}
								<tr>
									<td class="text-center text-muted small">{row.rueckennummer ?? '–'}</td>
									<td class="fw-semibold">{row.name}</td>
									<td class="text-center">{row.match_nr}</td>
									{#each row.saetze as satz, i}
										<td class="text-end border-start" class:text-muted={satz.pfeil1 === null}>
											{val(satz.pfeil1)}
										</td>
										<td class="text-end" class:text-muted={satz.pfeil2 === null}>
											{val(satz.pfeil2)}
										</td>
									{/each}
									<td class="text-end fw-bold">{fmt(row.schnitt)}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			</div>
		</div>
		<p class="text-muted small">{$_('statistiken.hinweis_pfeilwerte')}</p>
	{/if}
{/if}

<style>
	.schnitt-col {
		min-width: 64px;
	}
	.match-col {
		min-width: 48px;
	}
	.pfeil-col {
		min-width: 36px;
	}
	.satz-header {
		min-width: 72px;
	}
</style>
