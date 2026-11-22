<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Alert, Progress } from '@sveltestrap/sveltestrap';
	import type { PublicMatchSatzchance } from '$lib/api/public';

	/** Rein darstellend: Laden und Polling übernimmt die Match-Seite (gemeinsam mit den Ergebnissen). */
	interface Props {
		data: PublicMatchSatzchance | null;
		homeName: string;
		awayName: string;
	}
	let { data, homeName, awayName }: Props = $props();

	const fmt = (n: number) => n.toLocaleString('de-DE', { minimumFractionDigits: 1 });
</script>

{#if data?.running}
	<div class="card shadow-sm border-0 mt-4">
		<div class="card-body">
			<h5 class="fw-semibold">
				{$_(
					data.home.remaining_arrows === 6 && data.away.remaining_arrows === 6
						? 'match_detail.satzchance_titel_naechster'
						: 'match_detail.satzchance_titel',
					{ values: { n: data.set_number } }
				)}
			</h5>
			<ul class="list-unstyled small mb-3">
				<li>
					{$_('match_detail.satzchance_zwischenstand', {
						values: {
							team: homeName,
							total: data.home.total,
							remaining: data.home.remaining_arrows
						}
					})}
				</li>
				<li>
					{$_('match_detail.satzchance_zwischenstand', {
						values: {
							team: awayName,
							total: data.away.total,
							remaining: data.away.remaining_arrows
						}
					})}
				</li>
			</ul>
			{#if data.chances}
				{@const c = data.chances}
				<div
					role="img"
					aria-label={$_('match_detail.satzchance_chart_label', {
						values: {
							home: homeName,
							homePct: fmt(c.home_win),
							draw: fmt(c.draw),
							away: awayName,
							awayPct: fmt(c.away_win)
						}
					})}
				>
					<Progress multi style="height: 1.75rem;">
						{#if c.home_win > 0}
							<Progress bar color="primary" value={c.home_win}>{fmt(c.home_win)} %</Progress>
						{/if}
						{#if c.draw > 0}
							<Progress bar color="secondary" value={c.draw}>{fmt(c.draw)} %</Progress>
						{/if}
						{#if c.away_win > 0}
							<Progress bar color="warning" class="text-dark" value={c.away_win}
								>{fmt(c.away_win)} %</Progress
							>
						{/if}
					</Progress>
				</div>
				<ul class="list-inline small mt-2 mb-2">
					<li class="list-inline-item">
						<span class="badge bg-primary">&nbsp;</span>
						{$_('match_detail.satzchance_sieg', { values: { team: homeName } })}
						{fmt(c.home_win)} %
					</li>
					<li class="list-inline-item">
						<span class="badge bg-secondary">&nbsp;</span>
						{$_('match_detail.satzchance_unentschieden')}
						{fmt(c.draw)} %
					</li>
					<li class="list-inline-item">
						<span class="badge bg-warning">&nbsp;</span>
						{$_('match_detail.satzchance_sieg', { values: { team: awayName } })}
						{fmt(c.away_win)} %
					</li>
				</ul>
				<p class="text-muted small mb-0">{$_('match_detail.satzchance_hinweis')}</p>
			{:else}
				<Alert color="info" class="mb-0">{$_('match_detail.satzchance_zu_wenig_daten')}</Alert>
			{/if}
		</div>
	</div>
{/if}
