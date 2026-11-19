<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Badge, Spinner } from '@sveltestrap/sveltestrap';
	import { publicApi, type PublicTeamComeback } from '$lib/api/public';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		teamId: number;
		leagueId: number;
	}
	let { teamId, leagueId }: Props = $props();

	const DEFICITS = [2, 4];

	let deficit = $state(4);
	let data = $state<PublicTeamComeback | null>(null);
	let loading = $state(true);

	$effect(() => {
		const id = teamId;
		const z = deficit;
		let cancelled = false;
		loading = true;
		data = null;
		publicApi
			.getTeamComeback(id, z)
			.then((d) => {
				if (!cancelled) data = d;
			})
			.catch((e) => {
				// 404 = Veranstaltung noch nicht laufend → einfach kein Inhalt
				if (!cancelled && (e as { status?: number })?.status !== 404) toastFromError(e);
			})
			.finally(() => {
				if (!cancelled) loading = false;
			});
		return () => {
			cancelled = true;
		};
	});

	const OUTCOME = {
		W: { color: 'success', short: 'mannschaft.verlauf_sieg', full: 'mannschaft.verlauf_sieg_voll' },
		D: {
			color: 'secondary',
			short: 'mannschaft.verlauf_unentschieden',
			full: 'mannschaft.verlauf_unentschieden_voll'
		},
		L: {
			color: 'danger',
			short: 'mannschaft.verlauf_niederlage',
			full: 'mannschaft.verlauf_niederlage_voll'
		}
	} as const;

	const fmtDate = (iso: string | null) =>
		iso
			? new Date(iso + 'T00:00:00').toLocaleDateString('de-DE', {
					day: '2-digit',
					month: '2-digit',
					year: 'numeric'
				})
			: '–';
	const fmtProgression = (p: [number, number][]) => p.map(([a, b]) => `${a}:${b}`).join(' → ');
	const hasData = $derived(!!data && (data.deficits.total > 0 || data.lead_surrendered.total > 0));
</script>

<div class="d-flex align-items-center gap-2 mb-3">
	<label for="comeback-deficit" class="form-label mb-0">{$_('mannschaft.comeback_label')}</label>
	<select
		id="comeback-deficit"
		class="form-select form-select-sm w-auto"
		value={String(deficit)}
		onchange={(e) => (deficit = Number(e.currentTarget.value))}
	>
		{#each DEFICITS as n (n)}
			<option value={String(n)}>{n}</option>
		{/each}
	</select>
</div>

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if !data || !hasData}
	<p class="text-muted mb-0">{$_('mannschaft.comeback_keine')}</p>
{:else}
	<div class="row g-3">
		<div class="col-12 col-md-6">
			<div class="border rounded p-3 h-100">
				<h3 class="h6">{$_('mannschaft.comeback_rueckstaende')}</h3>
				<div class="d-flex flex-wrap gap-2 mb-2">
					<Badge color="success" class="fs-6"
						>{$_('mannschaft.comeback_gedreht')}: {data.deficits.turned}</Badge
					>
					<Badge color="secondary" class="fs-6"
						>{$_('mannschaft.comeback_unentschieden')}: {data.deficits.drawn}</Badge
					>
					<Badge color="danger" class="fs-6"
						>{$_('mannschaft.comeback_verloren')}: {data.deficits.lost}</Badge
					>
				</div>
				<p class="text-muted small mb-0">
					{$_('mannschaft.comeback_gesamt', { values: { n: data.deficits.total } })}
					{#if data.deficits.comeback_rate !== null}
						· {$_('mannschaft.comeback_quote', {
							values: { n: data.deficits.comeback_rate.toFixed(1) }
						})}
					{/if}
				</p>
			</div>
		</div>
		<div class="col-12 col-md-6">
			<div class="border rounded p-3 h-100">
				<h3 class="h6">{$_('mannschaft.comeback_vorsprung')}</h3>
				{#if data.lead_surrendered.total === 0}
					<p class="text-muted mb-0">{$_('mannschaft.comeback_vorsprung_keiner')}</p>
				{:else}
					<p class="fs-4 fw-semibold mb-1">
						{$_('mannschaft.comeback_vorsprung_wert', {
							values: {
								abgegeben: data.lead_surrendered.surrendered,
								gesamt: data.lead_surrendered.total
							}
						})}
					</p>
					{#if data.lead_surrendered.rate !== null}
						<p class="text-muted small mb-0">
							{$_('mannschaft.comeback_vorsprung_quote', {
								values: { n: data.lead_surrendered.rate.toFixed(1) }
							})}
						</p>
					{/if}
				{/if}
			</div>
		</div>
	</div>

	{#if data.encounters.length > 0}
		<div class="table-responsive mt-3">
			<table class="table table-sm table-striped table-hover mb-2">
				<thead>
					<tr>
						<th scope="col">{$_('mannschaft.comeback_tag')}</th>
						<th scope="col">{$_('mannschaft.comeback_datum')}</th>
						<th scope="col">{$_('mannschaft.comeback_gegner')}</th>
						<th scope="col">{$_('mannschaft.comeback_typ')}</th>
						<th scope="col">{$_('mannschaft.comeback_verlauf')}</th>
						<th scope="col">{$_('mannschaft.comeback_ausgang')}</th>
						<th scope="col"></th>
					</tr>
				</thead>
				<tbody>
					{#each data.encounters as e (`${e.match_id}-${e.type}`)}
						<tr>
							<td>{e.match_day_number}</td>
							<td>{fmtDate(e.date)}</td>
							<td>{e.opponent_name ?? '–'}</td>
							<td>
								{$_(
									e.type === 'deficit'
										? 'mannschaft.comeback_typ_rueckstand'
										: 'mannschaft.comeback_typ_vorsprung'
								)}
							</td>
							<td class="text-nowrap">{fmtProgression(e.progression)}</td>
							<td>
								<Badge color={OUTCOME[e.outcome].color} title={$_(OUTCOME[e.outcome].full)}
									>{$_(OUTCOME[e.outcome].short)}</Badge
								>
							</td>
							<td class="text-end">
								<a href="/ligen/{leagueId}/match/{e.match_id}"
									>{$_('mannschaft.comeback_details')}</a
								>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
	<p class="text-muted small mb-0">{$_('mannschaft.comeback_erklaerung')}</p>
{/if}
