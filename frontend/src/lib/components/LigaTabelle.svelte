<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { wettkampfApi, type TabellenEintrag, type Wettkampftag } from '$lib/api/wettkampf';
	import { Spinner, Card, CardBody, CardHeader, Icon, Tooltip } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';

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
		/**
		 * Wettkampftag, dessen manueller Tabellen-Vorteil gilt (Issue #71).
		 * Wird zugleich als Kontext für das Setzen/Entfernen des Vorteils genutzt.
		 */
		wettkampftagId?: number;
		/**
		 * Darf der aktuelle Nutzer den Vorteil für diesen Wettkampftag setzen/entfernen?
		 */
		canManageVorteil?: boolean;
	}

	let {
		veranstaltungId,
		token,
		beforeTag = undefined,
		showFilters = false,
		wettkampftagId = undefined,
		canManageVorteil = false
	}: Props = $props();

	let tabelle = $state<TabellenEintrag[]>([]);
	let wettkampftage = $state<Wettkampftag[]>([]);
	let loading = $state(true);
	let togglingId = $state<number | null>(null);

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
		try {
			tabelle = await wettkampfApi.getTabelle(tkn, vid, ebt, wettkampftagId);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	function onTagFilterChange(e: Event) {
		const val = (e.target as HTMLSelectElement).value;
		filterBeforeTag = val === '' ? undefined : Number(val);
	}

	/** Gleichstand bei Matchpunkte + Satzdifferenz mit einem Tabellen-Nachbarn (Issue #71). */
	function isTiedWithNeighbor(i: number): boolean {
		const cur = tabelle[i];
		const prev = tabelle[i - 1];
		const next = tabelle[i + 1];
		const sameAs = (other: TabellenEintrag | undefined) =>
			!!other &&
			other.matchpunkte === cur.matchpunkte &&
			other.satzpunkte_netto === cur.satzpunkte_netto;
		return sameAs(prev) || sameAs(next);
	}

	async function toggleVorteil(eintrag: TabellenEintrag) {
		if (!wettkampftagId) return;
		togglingId = eintrag.mannschaft_id;
		try {
			if (eintrag.hat_vorteil) {
				await wettkampfApi.removeVorteil(token, wettkampftagId, eintrag.mannschaft_id);
			} else {
				await wettkampfApi.setVorteil(token, wettkampftagId, eintrag.mannschaft_id);
			}
			await loadTabelle(token, veranstaltungId, effectiveBeforeTag);
		} catch (e) {
			toastFromError(e);
		} finally {
			togglingId = null;
		}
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
		{#if loading}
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
							{#if wettkampftagId}<th style="width:40px"></th>{/if}
						</tr>
					</thead>
					<tbody>
						{#each tabelle as eintrag, i (eintrag.mannschaft_id)}
							<tr>
								<td class="fw-bold ps-3">{i + 1}</td>
								<td>
									{eintrag.mannschaft_name}
									{#if eintrag.hat_vorteil}
										<Icon
											id="vorteil-badge-{eintrag.mannschaft_id}"
											name="star-fill"
											class="text-warning ms-1"
										/>
										<Tooltip target="vorteil-badge-{eintrag.mannschaft_id}" delay={500}>
											{$_('tabelle.vorteil_badge_tooltip')}
										</Tooltip>
									{/if}
								</td>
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
								{#if wettkampftagId}
									<td class="text-end pe-3">
										{#if canManageVorteil && (isTiedWithNeighbor(i) || eintrag.hat_vorteil)}
											<button
												id="vorteil-toggle-{eintrag.mannschaft_id}"
												type="button"
												class="btn btn-sm py-0 px-1 border-0 bg-transparent"
												disabled={togglingId === eintrag.mannschaft_id}
												onclick={() => toggleVorteil(eintrag)}
											>
												<Icon
													name={eintrag.hat_vorteil ? 'star-fill' : 'star'}
													class={eintrag.hat_vorteil ? 'text-warning' : 'text-muted'}
												/>
											</button>
											<Tooltip target="vorteil-toggle-{eintrag.mannschaft_id}" delay={500}>
												{eintrag.hat_vorteil
													? $_('tabelle.vorteil_entfernen')
													: $_('tabelle.vorteil_setzen')}
											</Tooltip>
										{/if}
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
