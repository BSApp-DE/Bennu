<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import {
		publicApi,
		type PublicMannschaft,
		type PublicVeranstaltung,
		type PublicWettkampftag,
		type SchuetzeSchnitt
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
	let selectedVaId = $state<number | null>(null);
	let selectedMannschaftId = $state<number | null>(null);
	let loadingVa = $state(true);
	let loadingSchnitte = $state(false);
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
		if (ms.length > 0) {
			selectedMannschaftId = ms[0].id;
			await loadSchnitte(vaId, ms[0].id);
		} else {
			selectedMannschaftId = null;
		}
	}

	async function loadSchnitte(vaId: number, mannschaftId: number) {
		loadingSchnitte = true;
		error = '';
		try {
			schnitte = await publicApi.getStatistikSchnitte(vaId, mannschaftId);
		} catch {
			error = $_('statistiken.error_load');
		} finally {
			loadingSchnitte = false;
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
		await loadSchnitte(selectedVaId, id);
	}

	function fmt(n: number | null): string {
		return n !== null ? n.toFixed(2) : '–';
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

	<!-- Statistiktabelle -->
	{#if loadingSchnitte}
		<div class="text-center py-5"><Spinner /></div>
	{:else if schnitte.length === 0}
		<p class="text-muted text-center py-4">{$_('statistiken.keine_statistiken')}</p>
	{:else}
		<div class="card shadow-sm border-0">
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
		<p class="text-muted small mt-2">{$_('statistiken.hinweis')}</p>
	{/if}
{/if}

<style>
	.schnitt-col {
		min-width: 64px;
	}
</style>
