<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import {
		publicApi,
		type PublicVeranstaltung,
		type PublicWettkampftag,
		type TabellenEintrag
	} from '$lib/api/public';
	import PublicSaisonPrognose from '$lib/components/PublicSaisonPrognose.svelte';
	import { Spinner, Icon } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';

	const PHASE_LABELS: Record<number, string> = { 1: 'Geplant', 2: 'Laufend', 3: 'Abgeschlossen' };
	const LS_SPORTJAHR = 'tabelle_sportjahr';

	interface Props {
		ligaId: number;
	}
	let { ligaId }: Props = $props();

	let veranstaltungen = $state<PublicVeranstaltung[]>([]);
	let wettkampftage = $state<PublicWettkampftag[]>([]);
	let tabelle = $state<TabellenEintrag[]>([]);
	let selectedVaId = $state<number | null>(null);
	let beforeTag = $state<number | undefined>(undefined);
	let loadingVa = $state(true);
	let loadingTabelle = $state(false);
	let avgSortDir = $state<'asc' | 'desc' | null>(null);

	const selectedVa = $derived(veranstaltungen.find((v) => v.id === selectedVaId) ?? null);
	const sportjahre = $derived(
		[...new Set(veranstaltungen.map((v) => v.sport_year))].sort((a, b) => b - a)
	);
	const angezeigteTabelle = $derived.by(() => {
		if (!avgSortDir) return tabelle;
		return [...tabelle].sort((a, b) => {
			const av = a.avg_set_score ?? -Infinity;
			const bv = b.avg_set_score ?? -Infinity;
			return avgSortDir === 'asc' ? av - bv : bv - av;
		});
	});

	function toggleAvgSort() {
		avgSortDir = avgSortDir === 'desc' ? 'asc' : avgSortDir === 'asc' ? null : 'desc';
	}

	function formatAvgSetScore(value: number | null): string {
		if (value === null) return '–';
		return value.toLocaleString('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
	}

	onMount(async () => {
		loadingVa = true;
		try {
			const va = await publicApi.listVeranstaltungen(ligaId);
			veranstaltungen = va;
			if (!va.length) return;

			const storedSj = localStorage.getItem(LS_SPORTJAHR);
			const storedVa = storedSj ? va.find((v) => v.sport_year === Number(storedSj)) : undefined;
			const laufend = va.find((v) => v.phase === 2);
			selectedVaId = (storedVa ?? laufend ?? va[0]).id;
		} catch (e) {
			toastFromError(e);
		} finally {
			loadingVa = false;
		}
	});

	$effect(() => {
		const vaId = selectedVaId;
		if (!vaId) {
			wettkampftage = [];
			tabelle = [];
			return;
		}
		loadAll(vaId);
	});

	async function loadAll(vaId: number) {
		beforeTag = undefined;
		avgSortDir = null;
		loadingTabelle = true;
		try {
			const [wt, tab] = await Promise.all([
				publicApi.listWettkampftage(vaId),
				publicApi.getTabelle(vaId)
			]);
			wettkampftage = wt;
			tabelle = tab;
		} catch (e) {
			toastFromError(e);
		} finally {
			loadingTabelle = false;
		}
	}

	function onSportjahrChange(e: Event) {
		const sj = Number((e.target as HTMLSelectElement).value);
		localStorage.setItem(LS_SPORTJAHR, String(sj));
		const va = veranstaltungen.find((v) => v.sport_year === sj);
		if (va) selectedVaId = va.id;
	}

	async function onBeforeTagChange(e: Event) {
		const val = (e.target as HTMLSelectElement).value;
		beforeTag = val === '' ? undefined : Number(val);
		if (!selectedVaId) return;
		loadingTabelle = true;
		try {
			tabelle = await publicApi.getTabelle(selectedVaId, beforeTag);
		} catch (e) {
			toastFromError(e);
		} finally {
			loadingTabelle = false;
		}
	}
</script>

{#if loadingVa}
	<div class="text-center py-5"><Spinner /></div>
{:else if veranstaltungen.length === 0}
	<p class="text-muted text-center py-5">
		<Icon name="calendar-x" class="d-block mx-auto mb-2 fs-3" />
		{$_('tabelle.no_veranstaltung')}
	</p>
{:else}
	<!-- Filter-Zeile -->
	<div class="d-flex flex-wrap gap-3 align-items-end mb-4">
		{#if sportjahre.length > 1}
			<div>
				<label class="form-label fw-semibold mb-1" for="sj-select">
					{$_('tabelle.sportjahr_label')}
				</label>
				<select
					id="sj-select"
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

		{#if selectedVa}
			<span
				class="badge"
				class:bg-success={selectedVa.phase === 2}
				class:bg-secondary={selectedVa.phase !== 2}
			>
				{PHASE_LABELS[selectedVa.phase] ?? ''}
			</span>
		{/if}

		{#if wettkampftage.length > 0}
			<div class="ms-auto">
				<label class="form-label fw-semibold mb-1" for="tag-select">
					{$_('tabelle.stand_label')}
				</label>
				<select
					id="tag-select"
					class="form-select form-select-sm"
					style="width:auto"
					value={beforeTag ?? ''}
					onchange={onBeforeTagChange}
				>
					<option value="">{$_('tabelle.gesamtwertung')}</option>
					{#each wettkampftage as wt (wt.id)}
						<option value={wt.day_number + 1}>
							{$_('tabelle.stand_nach_tag', { values: { n: wt.day_number } })}
						</option>
					{/each}
				</select>
			</div>
		{/if}
	</div>

	<!-- Tabelle -->
	{#if loadingTabelle}
		<div class="text-center py-5"><Spinner /></div>
	{:else if tabelle.length === 0}
		<p class="text-muted text-center py-4">{$_('datatable.empty')}</p>
	{:else}
		<div class="card">
			<div class="card-header fw-semibold">
				<Icon name="bar-chart-line" class="me-1" />{$_('liga_detail.tab_tabelle')}
			</div>
			<div class="card-body p-0">
				<div class="table-responsive">
					<table class="table table-striped table-hover align-middle mb-0">
						<thead>
							<tr>
								<th style="width:50px">{$_('durchfuehrung.tabelle_pos')}</th>
								<th>{$_('durchfuehrung.tabelle_mannschaft')}</th>
								<th class="text-end">{$_('durchfuehrung.tabelle_mp')}</th>
								<th class="text-end">{$_('durchfuehrung.tabelle_sp')}</th>
								<th
									class="text-end"
									role="button"
									title={$_('durchfuehrung.tabelle_avg_satz_tooltip')}
									onclick={toggleAvgSort}
								>
									{$_('durchfuehrung.tabelle_avg_satz')}
									{#if avgSortDir}
										<Icon
											name={avgSortDir === 'desc' ? 'caret-down-fill' : 'caret-up-fill'}
											class="ms-1"
										/>
									{/if}
								</th>
							</tr>
						</thead>
						<tbody>
							{#each angezeigteTabelle as eintrag (eintrag.team_id)}
								<tr>
									<td class="fw-bold ps-3">{eintrag.position}</td>
									<td>
										<span>{eintrag.team_name}</span>
										<span class="text-muted small ms-1">({eintrag.club_name})</span>
										{#if eintrag.has_advantage}
											<Icon
												id="vorteil-badge-{eintrag.team_id}"
												name="star-fill"
												class="text-warning ms-1"
												title={$_('tabelle.vorteil_badge_tooltip')}
											/>
										{/if}
									</td>
									<td class="text-end fw-semibold text-nowrap">
										{eintrag.match_points}
										<span class="text-muted fw-normal small ms-1"
											>({eintrag.match_points}:{eintrag.match_points_neg})</span
										>
									</td>
									<td
										class="text-end"
										class:text-success={eintrag.set_points_net >= 0}
										class:text-danger={eintrag.set_points_net < 0}
									>
										{eintrag.set_points_net >= 0 ? '+' : ''}{eintrag.set_points_net}
									</td>
									<td class="text-end">{formatAvgSetScore(eintrag.avg_set_score)}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			</div>
		</div>
	{/if}

	{#if selectedVa?.phase === 2}
		{#key selectedVa.id}
			<PublicSaisonPrognose veranstaltungId={selectedVa.id} />
		{/key}
	{/if}
{/if}
