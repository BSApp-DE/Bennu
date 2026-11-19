<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Badge, Icon, Spinner } from '@sveltestrap/sveltestrap';
	import { Chart, type ChartConfiguration } from 'chart.js/auto';
	import { publicApi, type PublicTeamStandingsHistory } from '$lib/api/public';
	import { theme } from '$lib/stores/theme.svelte';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		teamId: number;
		leagueId: number;
	}
	let { teamId, leagueId }: Props = $props();

	let data = $state<PublicTeamStandingsHistory | null>(null);
	let loading = $state(true);
	let canvas = $state<HTMLCanvasElement | null>(null);

	$effect(() => {
		const id = teamId;
		let cancelled = false;
		loading = true;
		data = null;
		publicApi
			.getTeamStandingsHistory(id)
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
	const pair = (a: number | null, b: number | null) =>
		a === null || b === null ? '–' : `${a}:${b}`;
	const signed = (n: number) => (n > 0 ? `+${n}` : String(n));

	function buildConfig(d: PublicTeamStandingsHistory, dark: boolean): ChartConfiguration {
		// Chart.js nutzt feste Standardfarben — aus den Bootstrap-Theme-Variablen überschreiben.
		const css = getComputedStyle(document.documentElement);
		const textColor = css.getPropertyValue('--bs-body-color').trim() || '#212529';
		const gridColor = css.getPropertyValue('--bs-border-color').trim() || 'rgba(0, 0, 0, 0.1)';
		const blue = dark ? '#6ea8fe' : '#0d6efd';
		const green = dark ? '#75b798' : '#198754';
		const maxPoints = Math.max(2, ...d.days.map((x) => x.match_points));
		return {
			type: 'line',
			data: {
				labels: d.days.map((x) => String(x.day_number)),
				datasets: [
					{
						label: $_('mannschaft.verlauf_platz'),
						data: d.days.map((x) => x.rank),
						yAxisID: 'yRank',
						borderColor: blue,
						backgroundColor: blue + '22',
						borderWidth: 2,
						pointRadius: 4,
						tension: 0.1
					},
					{
						label: $_('mannschaft.verlauf_matchpunkte'),
						data: d.days.map((x) => x.match_points),
						yAxisID: 'yPoints',
						borderColor: green,
						backgroundColor: green + '22',
						borderWidth: 2,
						pointRadius: 3,
						tension: 0.1
					}
				]
			},
			options: {
				responsive: true,
				maintainAspectRatio: true,
				scales: {
					x: {
						ticks: { color: textColor },
						grid: { color: gridColor },
						title: { display: true, text: $_('mannschaft.verlauf_x_achse'), color: textColor }
					},
					yRank: {
						position: 'left',
						reverse: true,
						min: 1,
						max: Math.max(d.team_count, 2),
						ticks: { stepSize: 1, color: textColor },
						grid: { color: gridColor },
						title: { display: true, text: $_('mannschaft.verlauf_platz'), color: textColor }
					},
					yPoints: {
						position: 'right',
						min: 0,
						max: maxPoints,
						ticks: { color: textColor, precision: 0 },
						grid: { drawOnChartArea: false },
						title: { display: true, text: $_('mannschaft.verlauf_matchpunkte'), color: textColor }
					}
				},
				plugins: {
					legend: { labels: { color: textColor } },
					tooltip: {
						callbacks: {
							title: (items) => {
								const day = d.days[items[0].dataIndex];
								return `${$_('mannschaft.verlauf_tag')} ${day.day_number} (${fmtDate(day.date)})`;
							}
						}
					}
				}
			}
		};
	}

	$effect(() => {
		if (!canvas || !data || data.days.length === 0) return;
		// `theme.resolved` als Abhängigkeit: Diagramm bei Theme-Wechsel neu zeichnen.
		const chart = new Chart(canvas, buildConfig(data, theme.resolved === 'dark'));
		return () => chart.destroy();
	});
</script>

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if !data || data.days.length === 0}
	<p class="text-muted mb-0">{$_('mannschaft.verlauf_keine')}</p>
{:else}
	<div role="img" aria-label={$_('mannschaft.verlauf_chart_label')}>
		<canvas bind:this={canvas} style="max-height: 320px;"></canvas>
	</div>
	<div class="table-responsive mt-3">
		<table class="table table-sm table-striped table-hover mb-2">
			<thead>
				<tr>
					<th scope="col">{$_('mannschaft.verlauf_tag')}</th>
					<th scope="col">{$_('mannschaft.verlauf_datum')}</th>
					<th scope="col" class="text-end">{$_('mannschaft.verlauf_platz')}</th>
					<th scope="col" class="text-end">{$_('mannschaft.verlauf_matchpunkte')}</th>
					<th scope="col" class="text-end">{$_('mannschaft.verlauf_satzpunkte')}</th>
					<th scope="col">{$_('mannschaft.verlauf_ergebnis')}</th>
				</tr>
			</thead>
			<tbody>
				{#each data.days as day (day.match_day_id)}
					<tr>
						<td>{day.day_number}</td>
						<td>{fmtDate(day.date)}</td>
						<td class="text-end">
							{day.rank}{#if day.has_advantage}
								<Icon
									name="star-fill"
									class="text-warning ms-1"
									title={$_('mannschaft.verlauf_vorteil')}
								/>
							{/if}
						</td>
						<td class="text-end">{day.match_points}</td>
						<td class="text-end">{signed(day.set_points_net)}</td>
						<td>
							{#if day.result}
								{#if day.result.outcome}
									<Badge
										color={OUTCOME[day.result.outcome].color}
										title={$_(OUTCOME[day.result.outcome].full)}
										class="me-1">{$_(OUTCOME[day.result.outcome].short)}</Badge
									>
								{/if}
								{pair(day.result.set_points_for, day.result.set_points_against)}
								{#if day.result.opponent_name}
									<span class="text-muted small">
										{$_('mannschaft.verlauf_gegen', { values: { name: day.result.opponent_name } })}
									</span>
								{/if}
								<a class="small ms-1" href="/ligen/{leagueId}/match/{day.result.match_id}"
									>{$_('mannschaft.verlauf_details')}</a
								>
							{:else}
								<span class="text-muted small">{$_('mannschaft.verlauf_kein_spiel')}</span>
							{/if}
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
	<p class="text-muted small mb-0">{$_('mannschaft.verlauf_hinweis')}</p>
{/if}
