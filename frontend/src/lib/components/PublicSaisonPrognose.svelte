<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Alert, Button, Icon, Spinner } from '@sveltestrap/sveltestrap';
	import { publicApi, type PublicSeasonSimulation } from '$lib/api/public';

	interface Props {
		veranstaltungId: number;
	}
	let { veranstaltungId }: Props = $props();

	let data = $state<PublicSeasonSimulation | null>(null);
	let loading = $state(false);
	let failed = $state(false);

	// Erst beim ersten Öffnen laden (hält den Tabelle-Tab schnell); danach kein erneuter Aufruf.
	async function load() {
		if (loading || data) return;
		loading = true;
		failed = false;
		try {
			data = await publicApi.getSaisonSimulation(veranstaltungId);
		} catch {
			failed = true;
		} finally {
			loading = false;
		}
	}

	function onToggle(e: Event) {
		if ((e.currentTarget as HTMLDetailsElement).open) load();
	}

	const fmt = (n: number) => n.toLocaleString('de-DE', { minimumFractionDigits: 1 });
	const fmtPct = (n: number) => (n > 0 ? `${fmt(n)} %` : '–');
	// Hintergrundintensität zusätzlich zum Zahlentext (nie nur Farbe)
	const shade = (n: number) => `background-color: rgba(13, 110, 253, ${(n / 100) * 0.5});`;
	const fmtDate = (iso: string) =>
		new Date(iso).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' });

	const places = $derived(data?.teams.length ?? 0);
	// Platz-Spalten der Auf-/Abstiegszone (vom Ligaleiter je Veranstaltung festgelegt)
	const inPromotion = (place: number) => place <= (data?.promotion_places ?? 0);
	const inRelegation = (place: number) => place > places - (data?.relegation_places ?? 0);

	const reasonKey: Record<string, string> = {
		not_enough_data: 'tabelle.prognose_zu_wenig_daten',
		not_running: 'tabelle.prognose_nicht_laufend',
		not_calculated: 'tabelle.prognose_nicht_berechnet'
	};
</script>

{#if data?.reason !== 'knockout_mode'}
	<details class="card shadow-sm border-0 mt-4" ontoggle={onToggle}>
		<summary class="card-body fw-semibold" style="cursor: pointer;">
			<Icon name="graph-up-arrow" class="me-1" />
			{$_('tabelle.prognose_titel')}
		</summary>
		<div class="card-body pt-0">
			{#if loading}
				<div class="text-center py-3">
					<Spinner size="sm" />
					<span class="visually-hidden">{$_('tabelle.prognose_laden')}</span>
				</div>
			{:else if failed}
				<Alert color="danger" class="mb-0">
					{$_('tabelle.prognose_fehler')}
					<Button size="sm" color="secondary" class="ms-2" onclick={load}>
						{$_('tabelle.prognose_erneut')}
					</Button>
				</Alert>
			{:else if data && !data.available}
				<Alert color="info" class="mb-0">
					{$_(reasonKey[data.reason ?? 'not_calculated'] ?? 'tabelle.prognose_nicht_berechnet')}
				</Alert>
			{:else if data}
				<div class="table-responsive">
					<table
						class="table table-sm align-middle text-center mb-2"
						aria-label={$_('tabelle.prognose_matrix_label')}
					>
						<thead class="table-light">
							<tr>
								<th class="text-start">{$_('durchfuehrung.tabelle_mannschaft')}</th>
								{#each Array.from({ length: places }, (_v, i) => i + 1) as place (place)}
									<th
										title={$_('tabelle.prognose_col_platz', { values: { n: place } })}
										class:text-success={inPromotion(place)}
										class:text-danger={inRelegation(place)}
									>
										{place}.
										{#if inPromotion(place)}<Icon name="arrow-up-circle" class="ms-1" />{/if}
										{#if inRelegation(place)}<Icon name="arrow-down-circle" class="ms-1" />{/if}
									</th>
								{/each}
								<th>{$_('tabelle.prognose_col_meister')}</th>
								<th>{$_('tabelle.prognose_col_erwartet')}</th>
								{#if data.promotion_places > 0}
									<th class="text-success">{$_('tabelle.prognose_col_aufstieg')}</th>
								{/if}
								{#if data.relegation_places > 0}
									<th class="text-danger">{$_('tabelle.prognose_col_abstieg')}</th>
								{/if}
							</tr>
						</thead>
						<tbody>
							{#each data.teams as team (team.team_id)}
								<tr>
									<td class="text-start text-nowrap">{team.name}</td>
									{#each team.place_probabilities as p, i (i)}
										<td style={shade(p)}>{fmtPct(p)}</td>
									{/each}
									<td class="fw-semibold" style={shade(team.champion)}>{fmtPct(team.champion)}</td>
									<td>{fmt(team.expected_place)}</td>
									{#if data.promotion_places > 0}
										<td class="fw-semibold">{fmtPct(team.promotion_probability)}</td>
									{/if}
									{#if data.relegation_places > 0}
										<td class="fw-semibold">{fmtPct(team.relegation_probability)}</td>
									{/if}
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
				<p class="text-muted small mb-1">
					{#if data.data_day !== null}
						{$_('tabelle.prognose_hinweis', {
							values: {
								tag: data.data_day,
								datum: data.calculated_at ? fmtDate(data.calculated_at) : '–',
								laeufe: data.runs ?? 0
							}
						})}
					{:else}
						{$_('tabelle.prognose_hinweis_ohne_tag', {
							values: {
								datum: data.calculated_at ? fmtDate(data.calculated_at) : '–',
								laeufe: data.runs ?? 0
							}
						})}
					{/if}
				</p>
				{#if data.promotion_places > 0 || data.relegation_places > 0}
					<p class="text-muted small mb-0">
						{$_('tabelle.prognose_zonen', {
							values: { auf: data.promotion_places, ab: data.relegation_places }
						})}
					</p>
				{/if}
			{/if}
		</div>
	</details>
{/if}
