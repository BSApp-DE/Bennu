<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Alert, Badge, Spinner } from '@sveltestrap/sveltestrap';
	import { publicApi, type PublicMannschaft, type PublicTeamComparison } from '$lib/api/public';
	import TeamForecast from './TeamForecast.svelte';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		teamId: number;
		eventId: number;
		leagueId: number;
		/** Per Deep-Link (`?gegner=<id>`) vorgewählter Gegner */
		initialOpponentId?: number | null;
	}
	let { teamId, eventId, leagueId, initialOpponentId = null }: Props = $props();

	let opponents = $state<PublicMannschaft[]>([]);
	let loadingOpponents = $state(true);
	let selected = $state<string>('');
	let data = $state<PublicTeamComparison | null>(null);
	let loading = $state(false);

	$effect(() => {
		const tid = teamId;
		const eid = eventId;
		const pre = initialOpponentId;
		let cancelled = false;
		loadingOpponents = true;
		publicApi
			.listMannschaften(eid)
			.then((list) => {
				if (cancelled) return;
				// lokale Variable: `opponents` hier nicht lesen (sonst Abhängigkeit des Effekts)
				const others = list.filter((m) => m.id !== tid);
				opponents = others;
				selected = pre !== null && others.some((m) => m.id === pre) ? String(pre) : '';
			})
			.catch((e) => {
				if (!cancelled) toastFromError(e);
			})
			.finally(() => {
				if (!cancelled) loadingOpponents = false;
			});
		return () => {
			cancelled = true;
		};
	});

	$effect(() => {
		const tid = teamId;
		const opp = selected;
		data = null;
		if (!opp) {
			loading = false;
			return;
		}
		let cancelled = false;
		loading = true;
		publicApi
			.getTeamComparison(tid, Number(opp))
			.then((d) => {
				if (!cancelled) data = d;
			})
			.catch((e) => {
				if (!cancelled) toastFromError(e);
			})
			.finally(() => {
				if (!cancelled) loading = false;
			});
		return () => {
			cancelled = true;
		};
	});

	const fmtDate = (iso: string | null) =>
		iso
			? new Date(iso + 'T00:00:00').toLocaleDateString('de-DE', {
					day: '2-digit',
					month: '2-digit',
					year: 'numeric'
				})
			: '–';
	const pair = (a: number | null, b: number | null) =>
		a === null || b === null ? '–' : `${a}:${b}`;
</script>

{#if loadingOpponents}
	<div class="text-center py-4"><Spinner /></div>
{:else if opponents.length === 0}
	<p class="text-muted mb-0">{$_('mannschaft.vergleich_keine_gegner')}</p>
{:else}
	<div class="d-flex flex-wrap align-items-center gap-2 mb-3">
		<label for="opponent-select" class="form-label mb-0">{$_('mannschaft.vergleich_gegner')}</label>
		<select
			id="opponent-select"
			class="form-select w-auto"
			value={selected}
			onchange={(e) => (selected = e.currentTarget.value)}
		>
			<option value="">{$_('mannschaft.vergleich_gegner_waehlen')}</option>
			{#each opponents as o (o.id)}
				<option value={String(o.id)}>{o.name}</option>
			{/each}
		</select>
	</div>

	{#if !selected}
		<p class="text-muted mb-0">{$_('mannschaft.vergleich_hinweis_waehlen')}</p>
	{:else if loading}
		<div class="text-center py-4"><Spinner /></div>
	{:else if data}
		{#if data.encounters.length === 0}
			<Alert color="info" class="mb-0">
				{$_('mannschaft.vergleich_keine_begegnung', {
					values: { team: data.team.name, opponent: data.opponent.name }
				})}
			</Alert>
		{:else}
			<p class="text-muted small mb-2">
				{$_('mannschaft.vergleich_bilanz', { values: { team: data.team.name } })}
			</p>
			<div class="d-flex flex-wrap align-items-center gap-2 mb-3">
				<Badge color="success" class="fs-6">{$_('mannschaft.bilanz_siege')}: {data.wins}</Badge>
				<Badge color="secondary" class="fs-6">
					{$_('mannschaft.bilanz_unentschieden')}: {data.draws}
				</Badge>
				<Badge color="danger" class="fs-6">
					{$_('mannschaft.bilanz_niederlagen')}: {data.losses}
				</Badge>
				<span class="ms-2">
					{$_('mannschaft.bilanz_satzpunkte')}:
					<strong>{data.set_points_for}:{data.set_points_against}</strong>
				</span>
			</div>
			<div class="table-responsive">
				<table class="table table-sm table-striped table-hover mb-0">
					<thead>
						<tr>
							<th scope="col">{$_('mannschaft.vergleich_tag')}</th>
							<th scope="col">{$_('mannschaft.vergleich_datum')}</th>
							<th scope="col" class="text-end">{$_('mannschaft.vergleich_satzpunkte')}</th>
							<th scope="col" class="text-end">{$_('mannschaft.vergleich_matchpunkte')}</th>
							<th scope="col"></th>
						</tr>
					</thead>
					<tbody>
						{#each data.encounters as e (e.match_id)}
							{@const played = e.set_points_for !== null}
							<tr>
								<td>{e.match_day_number}</td>
								<td>{fmtDate(e.date)}</td>
								<td class="text-end">{pair(e.set_points_for, e.set_points_against)}</td>
								<td class="text-end">{pair(e.match_points_for, e.match_points_against)}</td>
								<td class="text-end">
									{#if played}
										<a href="/ligen/{leagueId}/match/{e.match_id}"
											>{$_('mannschaft.vergleich_details')}</a
										>
									{:else}
										<span class="text-muted small">{$_('mannschaft.vergleich_offen')}</span>
									{/if}
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
		<TeamForecast
			teamId={data.team.id}
			opponentId={data.opponent.id}
			teamName={data.team.name}
			opponentName={data.opponent.name}
		/>
	{/if}
{/if}
