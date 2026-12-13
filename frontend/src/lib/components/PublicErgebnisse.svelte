<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { resolve } from '$app/paths';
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

	// Matchpunkte-Badge: Sieg grün, Niederlage rot, Unentschieden grau
	function mpBadge(own: number | null, other: number | null): string {
		if (own === null || other === null) return 'text-bg-light border';
		if (own > other) return 'text-bg-success';
		if (own < other) return 'text-bg-danger';
		return 'text-bg-secondary';
	}

	function val(n: number | null): string {
		return n !== null ? String(n) : '–';
	}

	// Begegnungen je Match (Runde) gruppieren: eine Card pro Match
	const rounds = $derived(
		[...new Set(ergebnisse.map((r) => r.round))]
			.sort((a, b) => a - b)
			.map((round) => ({
				round,
				rows: ergebnisse.filter((r) => r.round === round).sort((a, b) => a.pairing - b.pairing)
			}))
	);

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
		<div class="rounds-grid">
			{#each rounds as round (round.round)}
				<div>
					<div class="card h-100">
						<div class="card-header fw-semibold">
							<Icon name="list-ol" class="me-1" />{$_('ergebnisse.col_match')}
							{round.round}
						</div>
						<div class="table-responsive">
							<table class="table align-middle mb-0 ergebnisse-table">
								<thead>
									<tr>
										<th>{$_('ergebnisse.col_mannschaft')}</th>
										<th class="text-end score-col">{$_('ergebnisse.col_satz1')}</th>
										<th class="text-end score-col">{$_('ergebnisse.col_satz2')}</th>
										<th class="text-end score-col">{$_('ergebnisse.col_satz3')}</th>
										<th class="text-end score-col">{$_('ergebnisse.col_satz4')}</th>
										<th class="text-end score-col">{$_('ergebnisse.col_satz5')}</th>
										<th class="text-center pts-sp">{$_('ergebnisse.col_satzpunkte')}</th>
										<th class="text-center pts-mp">{$_('ergebnisse.col_matchpunkte')}</th>
										<th class="go-col"
											><span class="visually-hidden">{$_('ergebnisse.btn_details')}</span></th
										>
									</tr>
								</thead>
								{#each round.rows as row, i (row.pairing)}
									<tbody
										class="match-group"
										class:striped={i % 2 === 1}
										onclick={(e) => {
											if (!(e.target as HTMLElement).closest('a'))
												goto(
													resolve('/ligen/[liga_id]/match/[match_id]', {
														liga_id: String(ligaId),
														match_id: String(row.match_id)
													})
												);
										}}
									>
										<tr class="team-row-home">
											<td class="fw-semibold">
												{row.team_name ?? '–'}
											</td>
											<td
												class="text-end"
												class:set-empty={row.set1 === null}
												data-label={$_('ergebnisse.col_saetze')}>{val(row.set1)}</td
											>
											<td class="text-end" class:set-empty={row.set2 === null}>{val(row.set2)}</td>
											<td class="text-end" class:set-empty={row.set3 === null}>{val(row.set3)}</td>
											<td class="text-end text-muted" class:set-empty={row.set4 === null}
												>{val(row.set4)}</td
											>
											<td class="text-end text-muted" class:set-empty={row.set5 === null}
												>{val(row.set5)}</td
											>
											<td class="text-center pts-sp"
												><span
													class="badge text-bg-secondary"
													data-label={$_('ergebnisse.col_satzpunkte')}
													>{val(row.set_points_home)}</span
												></td
											>
											<td class="text-center pts-mp">
												<span
													class="badge {mpBadge(row.match_points_home, row.match_points_away)}"
													data-label={$_('ergebnisse.col_matchpunkte')}
												>
													{val(row.match_points_home)}
												</span>
											</td>
											<td class="go-col" rowspan="2">
												<a
													href={resolve('/ligen/[liga_id]/match/[match_id]', {
														liga_id: String(ligaId),
														match_id: String(row.match_id)
													})}
													class="go-link"
													aria-label={$_('ergebnisse.btn_details')}
													title={$_('ergebnisse.btn_details')}
												>
													<Icon name="chevron-right" />
												</a>
											</td>
										</tr>
										<tr class="team-row-away">
											<td class="fw-semibold">{row.opponent_name ?? '–'}</td>
											<td
												class="text-end"
												class:set-empty={row.opponent_set1 === null}
												data-label={$_('ergebnisse.col_saetze')}>{val(row.opponent_set1)}</td
											>
											<td class="text-end" class:set-empty={row.opponent_set2 === null}
												>{val(row.opponent_set2)}</td
											>
											<td class="text-end" class:set-empty={row.opponent_set3 === null}
												>{val(row.opponent_set3)}</td
											>
											<td class="text-end text-muted" class:set-empty={row.opponent_set4 === null}
												>{val(row.opponent_set4)}</td
											>
											<td class="text-end text-muted" class:set-empty={row.opponent_set5 === null}
												>{val(row.opponent_set5)}</td
											>
											<td class="text-center pts-sp"
												><span
													class="badge text-bg-secondary"
													data-label={$_('ergebnisse.col_satzpunkte')}
													>{val(row.set_points_away)}</span
												></td
											>
											<td class="text-center pts-mp">
												<span
													class="badge {mpBadge(row.match_points_away, row.match_points_home)}"
													data-label={$_('ergebnisse.col_matchpunkte')}
												>
													{val(row.match_points_away)}
												</span>
											</td>
										</tr>
									</tbody>
								{/each}
							</table>
						</div>
					</div>
				</div>
			{/each}
		</div>
	{/if}
{/if}

<style>
	/* Spaltenzahl nach verfügbarer Breite statt nach Fensterbreite (Liga-Seite hat eine Seitenleiste) */
	.rounds-grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(500px, 100%), 1fr));
		gap: 1rem;
	}
	.ergebnisse-table .score-col {
		min-width: 40px;
	}
	.ergebnisse-table .pts-sp,
	.ergebnisse-table .pts-mp {
		min-width: 40px;
	}
	.ergebnisse-table .badge {
		min-width: 1.75rem;
		font-size: 0.75em;
	}
	.ergebnisse-table .go-col {
		width: 1%;
		padding-inline: 0.25rem;
	}
	.go-link {
		display: flex;
		align-items: center;
		justify-content: center;
		min-height: 2.5rem;
		min-width: 1.5rem;
		color: var(--bs-primary);
		text-decoration: none;
	}
	.match-group:hover .go-link,
	.go-link:focus-visible {
		color: var(--bs-link-hover-color);
		transform: translateX(2px);
	}
	.match-group > :global(tr.team-row-home > td.go-col) {
		border-bottom-width: 1px;
	}
	.match-group {
		cursor: pointer;
	}
	.match-group.striped > :global(tr > td) {
		background-color: var(--bs-table-striped-bg, rgba(0, 0, 0, 0.05));
	}
	.match-group:hover > :global(tr > td) {
		background-color: var(--bs-table-hover-bg, rgba(0, 0, 0, 0.075));
	}
	.match-group > :global(tr.team-row-away > td) {
		border-bottom-width: 1px;
	}
	.match-group > :global(tr.team-row-home > td) {
		border-bottom-width: 0;
	}
	/* Handy: kein gestauchtes Zahlenraster, sondern pro Mannschaft zwei Zeilen
	   (Name + SP/MP, darunter die Sätze). Schrift bleibt gut lesbar, Tippfläche ≥ 44 px. */
	@media (max-width: 575.98px) {
		.ergebnisse-table,
		.ergebnisse-table :global(thead),
		.ergebnisse-table :global(tbody) {
			display: block;
		}
		.ergebnisse-table :global(thead) {
			display: none;
		}
		.match-group {
			position: relative;
			padding: 0.5rem 2.75rem 0.5rem 0;
			border-bottom: 1px solid var(--bs-border-color);
		}
		.match-group:last-child {
			border-bottom: 0;
		}
		.match-group.striped {
			background-color: var(--bs-table-striped-bg, rgba(0, 0, 0, 0.05));
		}
		.match-group > :global(tr) {
			display: flex;
			flex-wrap: wrap;
			align-items: center;
			padding: 0.25rem 0 0.25rem 0.75rem;
		}
		.match-group > :global(tr > td),
		.match-group.striped > :global(tr > td),
		.match-group:hover > :global(tr > td) {
			padding: 0;
			border: 0;
			background: transparent;
			box-shadow: none;
		}
		.match-group > :global(tr > td:first-child) {
			flex: 1 1 100%;
			min-width: 0;
			font-size: 1rem;
		}
		.ergebnisse-table .pts-sp,
		.ergebnisse-table .pts-mp {
			min-width: 0;
			margin-left: 0.35rem;
			margin-top: 0.15rem;
			text-align: right;
		}
		.ergebnisse-table .pts-sp {
			order: 4;
			margin-left: auto;
		}
		.ergebnisse-table .pts-mp {
			order: 5;
		}
		.ergebnisse-table .badge {
			min-width: 0;
			padding: 0.4em 0.6em;
			font-size: 0.875rem;
			font-weight: 600;
		}
		.ergebnisse-table .badge::before {
			content: attr(data-label) ' ';
			font-weight: 500;
		}
		/* Sätze: eigene Zeile unter dem Namen */
		.match-group > :global(tr > td.text-end:not(.pts-sp):not(.pts-mp)) {
			order: 3;
			margin-right: 0.6rem;
			margin-top: 0.15rem;
			font-size: 0.9rem;
		}
		.match-group > :global(tr > td.set-empty) {
			display: none;
		}
		.match-group > :global(tr > td[data-label]:not(.pts-sp):not(.pts-mp))::before {
			content: attr(data-label);
			margin-right: 0.5rem;
			color: var(--bs-secondary-color);
			font-size: 0.8rem;
		}
		/* Pfeil: volle Höhe der Begegnung als Tippfläche */
		.ergebnisse-table .go-col {
			position: absolute;
			top: 0;
			right: 0;
			bottom: 0;
			width: 2.75rem;
		}
		.go-link {
			height: 100%;
			min-width: 2.75rem;
			font-size: 1rem;
		}
	}
</style>
