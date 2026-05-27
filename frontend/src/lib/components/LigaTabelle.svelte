<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { wettkampfApi, type TabellenEintrag, type Wettkampftag } from '$lib/api/wettkampf';
	import { Spinner, Alert, Card, CardBody, CardHeader } from '@sveltestrap/sveltestrap';

	interface Props {
		veranstaltungId: number;
		token: string;
		/**
		 * Wenn gesetzt: nur Ergebnisse vor diesem Tag zählen (für Startaufstellung-Ansicht).
		 * Wenn undefined: alle bisher gespielten Ergebnisse (Live-Tabelle).
		 */
		beforeTag?: number;
		/**
		 * Zeigt Filterzeile mit Wettkampftag-Auswahl (für eigenständige Ergebnisseite).
		 */
		showFilters?: boolean;
	}

	let { veranstaltungId, token, beforeTag = undefined, showFilters = false }: Props = $props();

	let tabelle = $state<TabellenEintrag[]>([]);
	let wettkampftage = $state<Wettkampftag[]>([]);
	let loading = $state(true);
	let error = $state('');

	// Interner Filter-State (nur aktiv wenn showFilters=true)
	// Wert: undefined = Gesamtwertung, sonst beforeTag-Wert für API
	let filterBeforeTag = $state<number | undefined>(undefined);

	const effectiveBeforeTag = $derived(showFilters ? filterBeforeTag : beforeTag);

	onMount(async () => {
		if (showFilters) {
			try {
				wettkampftage = await wettkampfApi.listWettkampftage(token, veranstaltungId);
			} catch {
				// nicht fatal — Filter zeigt dann keine Optionen
			}
		}
	});

	$effect(() => {
		// Explizit lesen, damit $effect die Abhängigkeiten trackt
		const tkn = token;
		const vid = veranstaltungId;
		const ebt = effectiveBeforeTag;
		if (tkn && vid) loadTabelle(tkn, vid, ebt);
	});

	async function loadTabelle(tkn: string, vid: number, ebt: number | undefined) {
		loading = true;
		error = '';
		try {
			tabelle = await wettkampfApi.getTabelle(tkn, vid, ebt);
		} catch {
			error = $_('durchfuehrung.error_load');
		} finally {
			loading = false;
		}
	}

	function onTagFilterChange(e: Event) {
		const val = (e.target as HTMLSelectElement).value;
		filterBeforeTag = val === '' ? undefined : Number(val);
	}
</script>

<Card class="mb-4 shadow-sm border-0">
	<CardHeader
		class="bg-transparent d-flex justify-content-between align-items-center flex-wrap gap-2"
	>
		<span class="fw-semibold">{$_('durchfuehrung.tabelle')}</span>

		{#if showFilters && wettkampftage.length > 0}
			<select class="form-select form-select-sm w-auto" onchange={onTagFilterChange}>
				<option value="">Gesamtwertung</option>
				{#each wettkampftage as wt (wt.id)}
					<option value={wt.tag + 1}>Stand nach Tag {wt.tag} ({wt.datum})</option>
				{/each}
			</select>
		{/if}
	</CardHeader>

	<CardBody class="p-0">
		{#if error}
			<Alert color="danger" class="m-3 mb-0">{error}</Alert>
		{:else if loading}
			<div class="text-center py-4"><Spinner /></div>
		{:else if tabelle.length === 0}
			<p class="text-muted text-center py-4 mb-0">{$_('datatable.empty')}</p>
		{:else}
			<div class="table-responsive">
				<table class="table table-striped table-hover align-middle mb-0">
					<thead class="table-light">
						<tr>
							<th style="width:50px">{$_('durchfuehrung.tabelle_pos')}</th>
							<th>{$_('durchfuehrung.tabelle_mannschaft')}</th>
							<th class="text-end">{$_('durchfuehrung.tabelle_mp')}</th>
							<th class="text-end">{$_('durchfuehrung.tabelle_sp')}</th>
						</tr>
					</thead>
					<tbody>
						{#each tabelle as eintrag, i (eintrag.mannschaft_id)}
							<tr>
								<td class="fw-bold ps-3">{i + 1}</td>
								<td>{eintrag.mannschaft_name}</td>
								<td class="text-end text-nowrap">
									{eintrag.matchpunkte}
									<span class="text-muted small ms-1">({eintrag.matchpunkte}:{eintrag.matchpunkte_neg})</span>
								</td>
								<td class="text-end">
									{eintrag.satzpunkte_netto >= 0 ? '+' + eintrag.satzpunkte_netto : eintrag.satzpunkte_netto}
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	</CardBody>
</Card>
