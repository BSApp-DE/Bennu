<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Alert, Progress, Spinner } from '@sveltestrap/sveltestrap';
	import { publicApi, type PublicTeamForecast } from '$lib/api/public';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		teamId: number;
		opponentId: number;
		teamName?: string;
		opponentName?: string;
		/** zusätzlicher Hinweis, z. B. auf der Match-Seite (Schätzung nutzt auch dieses Match) */
		matchContext?: boolean;
	}
	let {
		teamId,
		opponentId,
		teamName = '',
		opponentName = '',
		matchContext = false
	}: Props = $props();

	let data = $state<PublicTeamForecast | null>(null);
	let loading = $state(true);

	// Läuft nur bei geänderter Paarung neu: ein unveränderter Gegner löst keinen neuen Aufruf aus.
	$effect(() => {
		const tid = teamId;
		const oid = opponentId;
		let cancelled = false;
		data = null;
		loading = true;
		publicApi
			.getTeamForecast(tid, oid)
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

	const fmt = (n: number) => n.toLocaleString('de-DE', { minimumFractionDigits: 1 });
</script>

<section class="mt-4" aria-label={$_('mannschaft.prognose_titel')}>
	<h5 class="fw-semibold">{$_('mannschaft.prognose_titel')}</h5>
	{#if loading}
		<div class="text-center py-3"><Spinner size="sm" /></div>
	{:else if data}
		{#if !data.enough_data || !data.chances}
			<Alert color="info" class="mb-0">
				{$_('mannschaft.prognose_zu_wenig_daten', {
					values: {
						team: teamName || '#' + data.team_id,
						n: data.set_counts.team,
						opponent: opponentName || '#' + data.opponent_id,
						m: data.set_counts.opponent
					}
				})}
			</Alert>
		{:else}
			{@const c = data.chances}
			<div
				role="img"
				aria-label={$_('mannschaft.prognose_chart_label', {
					values: { win: fmt(c.win), draw: fmt(c.draw), loss: fmt(c.loss) }
				})}
			>
				<Progress multi style="height: 1.75rem;">
					{#if c.win > 0}
						<Progress bar color={matchContext ? 'primary' : 'success'} value={c.win}
							>{fmt(c.win)} %</Progress
						>
					{/if}
					{#if c.draw > 0}
						<Progress bar color="secondary" value={c.draw}>{fmt(c.draw)} %</Progress>
					{/if}
					{#if c.loss > 0}
						<Progress
							bar
							color={matchContext ? 'warning' : 'danger'}
							class={matchContext ? 'text-dark' : ''}
							value={c.loss}>{fmt(c.loss)} %</Progress
						>
					{/if}
				</Progress>
			</div>
			<ul class="list-inline small mt-2 mb-2">
				<li class="list-inline-item">
					<span class="badge {matchContext ? 'bg-primary' : 'bg-success'}">&nbsp;</span>
					{$_('mannschaft.prognose_sieg', { values: { team: teamName } })}
					{fmt(c.win)} %
				</li>
				{#if !data.knockout_mode}
					<li class="list-inline-item">
						<span class="badge bg-secondary">&nbsp;</span>
						{$_('mannschaft.prognose_unentschieden')}
						{fmt(c.draw)} %
					</li>
				{/if}
				<li class="list-inline-item">
					<span class="badge {matchContext ? 'bg-warning' : 'bg-danger'}">&nbsp;</span>
					{#if matchContext}
						{$_('mannschaft.prognose_sieg', { values: { team: opponentName } })}
					{:else}
						{$_('mannschaft.prognose_niederlage', { values: { team: teamName } })}
					{/if}
					{fmt(c.loss)} %
				</li>
			</ul>
			{#if data.expected_set_points}
				<p class="mb-2">
					{$_('mannschaft.prognose_erwartete_satzpunkte')}:
					<strong>
						{fmt(data.expected_set_points.team)} : {fmt(data.expected_set_points.opponent)}
					</strong>
				</p>
			{/if}
			{#if data.knockout_mode}
				<p class="small mb-2">{$_('mannschaft.prognose_ko')}</p>
			{/if}
			<p class="text-muted small mb-0">
				{$_('mannschaft.prognose_hinweis', {
					values: {
						team: teamName || '#' + data.team_id,
						n: data.set_counts.team,
						opponent: opponentName || '#' + data.opponent_id,
						m: data.set_counts.opponent
					}
				})}
				{#if matchContext}{$_('mannschaft.prognose_hinweis_match')}{/if}
			</p>
		{/if}
	{/if}
</section>
