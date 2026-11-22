<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import {
		publicApi,
		type BegegnungErgebnis,
		type PublicVeranstaltung,
		type PublicWettkampftag
	} from '$lib/api/public';
	import { downloadErgebnislistePdf } from '$lib/pdf/publicPrint';
	import { Spinner, Button, Icon } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		ligaId: number;
	}
	let { ligaId }: Props = $props();

	let veranstaltungen = $state<PublicVeranstaltung[]>([]);
	let wettkampftage = $state<PublicWettkampftag[]>([]);
	let ergebnisse = $state<BegegnungErgebnis[]>([]);
	let selectedVaId = $state<number | null>(null);
	let selectedTagId = $state<number | null>(null);
	let loadingVa = $state(true);
	let loadingErgebnisse = $state(false);
	let downloadingPdf = $state(false);

	const selectedVa = $derived(veranstaltungen.find((v) => v.id === selectedVaId) ?? null);
	const sportjahre = $derived(
		[...new Set(veranstaltungen.map((v) => v.sport_year))].sort((a, b) => b - a)
	);

	// Gewählte Saison/Wettkampftag stehen in der URL (?va=&tag=, replaceState) — so kommt man per
	// „Zurück" von einer Begegnung genau an dieselbe Stelle zurück.
	function rememberSelection(vaId: number | null, tagId: number | null) {
		const url = new URL($page.url);
		if (vaId === null || tagId === null) {
			url.searchParams.delete('va');
			url.searchParams.delete('tag');
		} else {
			url.searchParams.set('va', String(vaId));
			url.searchParams.set('tag', String(tagId));
		}
		// eslint-disable-next-line svelte/no-navigation-without-resolve -- Query-Update auf aktueller Route
		goto(url, { replaceState: true, keepFocus: true, noScroll: true });
	}

	function paramId(name: string): number | null {
		const raw = $page.url.searchParams.get(name);
		const id = raw === null ? NaN : Number(raw);
		return Number.isInteger(id) ? id : null;
	}

	onMount(async () => {
		loadingVa = true;
		try {
			const va = await publicApi.listVeranstaltungen(ligaId);
			veranstaltungen = va;
			if (!va.length) return;
			const remembered = va.find((v) => v.id === paramId('va'));
			const laufend = va.find((v) => v.phase === 2);
			const startVa = remembered ?? laufend ?? va[0];
			selectedVaId = startVa.id;
			await loadForVeranstaltung(startVa.id, remembered ? paramId('tag') : null);
		} catch (e) {
			toastFromError(e);
		} finally {
			loadingVa = false;
		}
	});

	async function loadForVeranstaltung(vaId: number, preferredTagId: number | null = null) {
		const wt = await publicApi.listWettkampftage(vaId);
		wettkampftage = wt;
		if (wt.length > 0) {
			const start = wt.find((w) => w.id === preferredTagId) ?? wt[0];
			selectedTagId = start.id;
			await loadErgebnisse(start.id);
		} else {
			selectedTagId = null;
			ergebnisse = [];
		}
	}

	async function loadErgebnisse(tagId: number) {
		loadingErgebnisse = true;
		try {
			ergebnisse = await publicApi.getErgebnisse(tagId);
		} catch (e) {
			toastFromError(e);
		} finally {
			loadingErgebnisse = false;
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
			rememberSelection(selectedVaId, selectedTagId);
		} catch (e) {
			toastFromError(e);
		} finally {
			loadingVa = false;
		}
	}

	async function selectTag(tagId: number) {
		if (tagId === selectedTagId) return;
		selectedTagId = tagId;
		rememberSelection(selectedVaId, tagId);
		await loadErgebnisse(tagId);
	}

	function val(n: number | null): string {
		return n !== null ? String(n) : '–';
	}

	const selectedTag = $derived(wettkampftage.find((w) => w.id === selectedTagId) ?? null);

	async function downloadErgebnisliste() {
		if (!selectedTagId || !selectedTag) return;
		downloadingPdf = true;
		try {
			await downloadErgebnislistePdf(selectedTagId, selectedTag.day_number);
		} catch (e) {
			toastFromError(e);
		} finally {
			downloadingPdf = false;
		}
	}
</script>

{#if loadingVa}
	<div class="text-center py-5"><Spinner /></div>
{:else if veranstaltungen.length === 0}
	<p class="text-muted text-center py-5">{$_('ergebnisse.no_veranstaltung')}</p>
{:else}
	<!-- Filter-Zeile -->
	<div class="d-flex flex-wrap gap-3 align-items-end mb-4">
		{#if sportjahre.length > 1}
			<div>
				<label class="form-label fw-semibold mb-1" for="erg-sj-select">
					{$_('ergebnisse.sportjahr_label')}
				</label>
				<select
					id="erg-sj-select"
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
	</div>

	<!-- Wettkampftag-Tabs + Download-Button -->
	{#if wettkampftage.length > 0}
		<div class="d-flex align-items-center flex-wrap gap-2 mb-4">
			<ul class="nav nav-pills flex-wrap gap-1 mb-0">
				{#each wettkampftage as wt (wt.id)}
					<li class="nav-item">
						<button
							type="button"
							class="nav-link"
							class:active={selectedTagId === wt.id}
							onclick={() => selectTag(wt.id)}
						>
							{$_('ergebnisse.tab_tag', { values: { n: wt.day_number } })}
						</button>
					</li>
				{/each}
			</ul>
			{#if selectedTagId && ergebnisse.length > 0}
				<Button
					color="primary"
					size="sm"
					class="ms-auto"
					disabled={downloadingPdf}
					onclick={downloadErgebnisliste}
				>
					{#if downloadingPdf}
						<Spinner size="sm" class="me-1" />
					{:else}
						<Icon name="file-earmark-pdf" class="me-1" />
					{/if}
					{$_('ergebnisse.btn_download_pdf')}
				</Button>
			{/if}
		</div>
	{/if}

	<!-- Ergebnistabelle -->
	{#if loadingErgebnisse}
		<div class="text-center py-5"><Spinner /></div>
	{:else if ergebnisse.length === 0}
		<p class="text-muted text-center py-4">{$_('ergebnisse.keine_ergebnisse')}</p>
	{:else}
		<div class="card shadow-sm border-0">
			<div class="card-body p-0">
				<div class="table-responsive">
					<table class="table table-striped table-hover align-middle mb-0 ergebnisse-table">
						<thead class="table-light">
							<tr>
								<th class="text-center">{$_('ergebnisse.col_match')}</th>
								<th>{$_('ergebnisse.col_mannschaft')}</th>
								<th class="text-end score-col">{$_('ergebnisse.col_satz1')}</th>
								<th class="text-end score-col">{$_('ergebnisse.col_satz2')}</th>
								<th class="text-end score-col">{$_('ergebnisse.col_satz3')}</th>
								<th class="text-end score-col">{$_('ergebnisse.col_satz4')}</th>
								<th class="text-end score-col">{$_('ergebnisse.col_satz5')}</th>
								<th>{$_('ergebnisse.col_mannschaft')}</th>
								<th class="text-end score-col">{$_('ergebnisse.col_satz1')}</th>
								<th class="text-end score-col">{$_('ergebnisse.col_satz2')}</th>
								<th class="text-end score-col">{$_('ergebnisse.col_satz3')}</th>
								<th class="text-end score-col">{$_('ergebnisse.col_satz4')}</th>
								<th class="text-end score-col">{$_('ergebnisse.col_satz5')}</th>
								<th class="text-center points-col">{$_('ergebnisse.col_satzpunkte')}</th>
								<th class="text-center points-col">{$_('ergebnisse.col_matchpunkte')}</th>
							</tr>
						</thead>
						<tbody>
							{#each ergebnisse as row (`${row.round}-${row.pairing}`)}
								<tr
									class="match-row"
									onclick={() => goto(`/ligen/${ligaId}/match/${row.match_id}`)}
								>
									<td class="text-center fw-bold">
										{row.round}
										<Icon
											name="chevron-right"
											class="match-chevron text-muted ms-1"
											style="font-size: 0.7rem;"
										/>
									</td>
									<td class="fw-semibold">{row.team_name ?? '–'}</td>
									<td class="text-end">{val(row.set1)}</td>
									<td class="text-end">{val(row.set2)}</td>
									<td class="text-end">{val(row.set3)}</td>
									<td class="text-end text-muted">{val(row.set4)}</td>
									<td class="text-end text-muted">{val(row.set5)}</td>
									<td class="fw-semibold">{row.opponent_name ?? '–'}</td>
									<td class="text-end">{val(row.opponent_set1)}</td>
									<td class="text-end">{val(row.opponent_set2)}</td>
									<td class="text-end">{val(row.opponent_set3)}</td>
									<td class="text-end text-muted">{val(row.opponent_set4)}</td>
									<td class="text-end text-muted">{val(row.opponent_set5)}</td>
									<td class="text-center fw-semibold">
										{val(row.set_points_home)}:{val(row.set_points_away)}
									</td>
									<td class="text-center fw-bold">
										{val(row.match_points_home)}:{val(row.match_points_away)}
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			</div>
		</div>
	{/if}
{/if}

<style>
	.ergebnisse-table .score-col {
		min-width: 44px;
	}
	.ergebnisse-table .points-col {
		min-width: 56px;
	}
	.match-row {
		cursor: pointer;
	}
	.match-row:hover :global(.match-chevron) {
		color: var(--bs-primary) !important;
	}
	:global([data-bs-theme='dark']) .match-row:hover :global(.match-chevron) {
		color: var(--bs-primary-text-emphasis) !important;
	}
</style>
