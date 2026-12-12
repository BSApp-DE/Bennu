<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import {
		publicApi,
		type PublicMannschaft,
		type PublicVeranstaltung,
		type PublicWettkampftag,
		type SchuetzeSchnitt,
		type SchuetzeSchnittAlle,
		type SchuetzePfeilwerteMatch
	} from '$lib/api/public';
	import { Spinner, Icon } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		ligaId: number;
	}
	let { ligaId }: Props = $props();

	let veranstaltungen = $state<PublicVeranstaltung[]>([]);
	let wettkampftage = $state<PublicWettkampftag[]>([]);
	let mannschaften = $state<PublicMannschaft[]>([]);
	let schnitte = $state<SchuetzeSchnitt[]>([]);
	let alleSchnitte = $state<SchuetzeSchnittAlle[]>([]);
	let pfeilwerte = $state<SchuetzePfeilwerteMatch[]>([]);
	let selectedVaId = $state<number | null>(null);
	// 0 = "Alle Vereine", >0 = Mannschaft-ID
	let selectedMannschaftId = $state<number | null>(null);
	let selectedPfeilwerteTagId = $state<number | null>(null);
	let loadingVa = $state(true);
	let loadingSchnitte = $state(false);
	let loadingPfeilwerte = $state(false);

	const selectedVa = $derived(veranstaltungen.find((v) => v.id === selectedVaId) ?? null);
	const sportjahre = $derived(
		[...new Set(veranstaltungen.map((v) => v.sport_year))].sort((a, b) => b - a)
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
		} catch (e) {
			toastFromError(e);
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
		pfeilwerte = [];
		if (ms.length > 0) {
			selectedMannschaftId = ms[0].id;
			const tagId = wt.length > 0 ? wt[0].id : null;
			selectedPfeilwerteTagId = tagId;
			await Promise.all([
				loadSchnitte(vaId, ms[0].id),
				tagId ? loadPfeilwerte(vaId, ms[0].id, tagId) : Promise.resolve()
			]);
		} else {
			selectedMannschaftId = null;
			selectedPfeilwerteTagId = null;
		}
	}

	async function loadSchnitte(vaId: number, mannschaftId: number) {
		loadingSchnitte = true;
		try {
			if (mannschaftId === 0) {
				alleSchnitte = await publicApi.getStatistikSchnitteAlle(vaId);
				schnitte = [];
			} else {
				schnitte = await publicApi.getStatistikSchnitte(vaId, mannschaftId);
				alleSchnitte = [];
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			loadingSchnitte = false;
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
		const va = veranstaltungen.find((v) => v.sport_year === sj);
		if (!va || va.id === selectedVaId) return;
		selectedVaId = va.id;
		loadingVa = true;
		try {
			await loadForVeranstaltung(va.id);
		} catch (e) {
			toastFromError(e);
		} finally {
			loadingVa = false;
		}
	}

	async function onMannschaftChange(e: Event) {
		const id = Number((e.target as HTMLSelectElement).value);
		if (id === selectedMannschaftId || !selectedVaId) return;
		selectedMannschaftId = id;
		if (id === 0) {
			pfeilwerte = [];
			await loadSchnitte(selectedVaId, 0);
		} else {
			await Promise.all([
				loadSchnitte(selectedVaId, id),
				selectedPfeilwerteTagId
					? loadPfeilwerte(selectedVaId, id, selectedPfeilwerteTagId)
					: Promise.resolve()
			]);
		}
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
					value={selectedVa?.sport_year ?? ''}
					onchange={onSportjahrChange}
				>
					{#each sportjahre as sj (sj)}
						<option value={sj}>{sj}/{sj + 1}</option>
					{/each}
				</select>
			</div>
		{:else if selectedVa}
			<span class="fw-semibold">{selectedVa.sport_year}/{selectedVa.sport_year + 1}</span>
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
					<option value={0}>{$_('statistiken.alle_vereine')}</option>
					{#each mannschaften as m (m.id)}
						<option value={m.id}>{m.name}</option>
					{/each}
				</select>
			</div>
		{/if}
	</div>

	<!-- ── Pfeilpunkteschnitt ──────────────────────────────────────────────── -->
	{#if loadingSchnitte}
		<div class="text-center py-4"><Spinner /></div>
	{:else if selectedMannschaftId === 0}
		<!-- Alle Vereine -->
		{#if alleSchnitte.length === 0}
			<p class="text-muted text-center py-3">{$_('statistiken.keine_statistiken_alle')}</p>
		{:else}
			<div class="card mb-2">
				<div class="card-header fw-semibold">
					<Icon name="bullseye" class="me-1" />{$_('statistiken.section_schnitt')}
				</div>
				<div class="card-body p-0">
					<div class="table-responsive">
						<table class="table table-striped table-hover align-middle mb-0">
							<thead>
								<tr>
									<th class="text-center" style="width:32px">#</th>
									<th>{$_('statistiken.col_name')}</th>
									<th>{$_('statistiken.col_verein')}</th>
									{#each wettkampftage as wt (wt.id)}
										<th class="text-end schnitt-col">
											{$_('statistiken.col_tag', { values: { n: wt.day_number } })}
										</th>
									{/each}
									<th class="text-end schnitt-col fw-bold">{$_('statistiken.col_saisonschnitt')}</th
									>
								</tr>
							</thead>
							<tbody>
								{#each alleSchnitte as row, i (row.member_id + '-' + row.club_name)}
									<tr>
										<td class="text-center text-muted small">{i + 1}</td>
										<td class="fw-semibold">
											<a href="/schuetzen/{row.member_id}" class="text-decoration-none text-body">
												{row.name}
											</a>
										</td>
										<td class="text-muted">{row.club_name}</td>
										{#each row.day_averages as s}
											<td class="text-end">{fmt(s)}</td>
										{/each}
										<td class="text-end fw-bold">{fmt(row.season_average)}</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				</div>
			</div>
			<p class="text-muted small mb-4">{$_('statistiken.hinweis_schnitt')}</p>
		{/if}
	{:else if schnitte.length === 0}
		<p class="text-muted text-center py-3">{$_('statistiken.keine_statistiken')}</p>
	{:else}
		<div class="card mb-2">
			<div class="card-header fw-semibold">
				<Icon name="bullseye" class="me-1" />{$_('statistiken.section_schnitt')}
			</div>
			<div class="card-body p-0">
				<div class="table-responsive">
					<table class="table table-striped table-hover align-middle mb-0">
						<thead>
							<tr>
								<th style="width:44px">{$_('statistiken.col_rueckennummer')}</th>
								<th>{$_('statistiken.col_name')}</th>
								{#each wettkampftage as wt (wt.id)}
									<th class="text-end schnitt-col">
										{$_('statistiken.col_tag', { values: { n: wt.day_number } })}
									</th>
								{/each}
								<th class="text-end schnitt-col fw-bold">{$_('statistiken.col_saisonschnitt')}</th>
							</tr>
						</thead>
						<tbody>
							{#each schnitte as row (row.member_id)}
								<tr>
									<td class="text-center text-muted small">{row.back_number ?? '–'}</td>
									<td class="fw-semibold">
										<a href="/schuetzen/{row.member_id}" class="text-decoration-none text-body">
											{row.name}
										</a>
									</td>
									{#each row.day_averages as s}
										<td class="text-end">{fmt(s)}</td>
									{/each}
									<td class="text-end fw-bold">{fmt(row.season_average)}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			</div>
		</div>
		<p class="text-muted small mb-4">{$_('statistiken.hinweis_schnitt')}</p>
	{/if}

	<!-- ── Pfeilwerte pro Match ───────────────────────────────────────────── -->
	{#if selectedMannschaftId === 0}<!-- Pfeilwerte nicht verfügbar im Gesamtvergleich -->{:else}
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
							{$_('statistiken.col_tag', { values: { n: wt.day_number } })}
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
			<div class="card mb-2">
				<div class="card-header fw-semibold">
					<Icon name="list-ol" class="me-1" />{$_('statistiken.section_pfeilwerte')}
				</div>
				<div class="card-body p-0">
					<div class="table-responsive">
						<table class="table table-striped table-hover align-middle mb-0 pfeilwerte-table">
							<thead>
								<tr>
									<th rowspan="2" style="width:44px">{$_('statistiken.col_rueckennummer')}</th>
									<th rowspan="2">{$_('statistiken.col_name')}</th>
									<th rowspan="2" class="text-center match-col">{$_('statistiken.col_match')}</th>
									{#each [1, 2, 3, 4, 5] as n (n)}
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
								{#each pfeilwerte as row (`${row.member_id}-${row.match_number}`)}
									<tr>
										<td class="text-center text-muted small">{row.back_number ?? '–'}</td>
										<td class="fw-semibold">{row.name}</td>
										<td class="text-center">{row.match_number}</td>
										{#each row.sets as satz}
											<td class="text-end border-start" class:text-muted={satz.arrow1 === null}>
												{val(satz.arrow1)}
											</td>
											<td class="text-end" class:text-muted={satz.arrow2 === null}>
												{val(satz.arrow2)}
											</td>
										{/each}
										<td class="text-end fw-bold">{fmt(row.average)}</td>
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
