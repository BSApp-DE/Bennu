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
	let expanded = $state<number[]>([]);

	function toggle(id: number) {
		expanded = expanded.includes(id) ? expanded.filter((x) => x !== id) : [...expanded, id];
	}

	$effect(() => {
		const id = teamId;
		let cancelled = false;
		loading = true;
		data = null;
		expanded = [];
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
					{@const open = expanded.includes(day.match_day_id)}
					<tr>
						<td>
							<button
								type="button"
								class="btn btn-link btn-sm p-0 text-decoration-none"
								aria-expanded={open}
								aria-controls="encounters-{day.match_day_id}"
								aria-label={$_(
									open ? 'mannschaft.verlauf_zuklappen' : 'mannschaft.verlauf_aufklappen',
									{
										values: { n: day.day_number }
									}
								)}
								onclick={() => toggle(day.match_day_id)}
							>
								<Icon name={open ? 'chevron-down' : 'chevron-right'} class="me-1" />{day.day_number}
							</button>
						</td>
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
							{#if day.encounters.length === 0}
								<span class="text-muted small">{$_('mannschaft.verlauf_kein_spiel')}</span>
							{:else}
								<Badge color="success" title={$_('mannschaft.verlauf_sieg_voll')} class="me-1"
									>{day.day_wins} {$_('mannschaft.verlauf_sieg')}</Badge
								>
								<Badge
									color="secondary"
									title={$_('mannschaft.verlauf_unentschieden_voll')}
									class="me-1">{day.day_draws} {$_('mannschaft.verlauf_unentschieden')}</Badge
								>
								<Badge color="danger" title={$_('mannschaft.verlauf_niederlage_voll')} class="me-1"
									>{day.day_losses} {$_('mannschaft.verlauf_niederlage')}</Badge
								>
								<span class="small"
									>{$_('mannschaft.verlauf_tag_mp', { values: { n: day.day_match_points } })} ·
									{day.day_set_points_for}:{day.day_set_points_against}</span
								>
							{/if}
						</td>
					</tr>
					{#if open}
						<tr id="encounters-{day.match_day_id}">
							<td colspan="6" class="bg-body-tertiary">
								{#if day.encounters.length === 0}
									<span class="text-muted small">{$_('mannschaft.verlauf_kein_spiel')}</span>
								{:else}
									<ul class="list-unstyled mb-0 small">
										{#each day.encounters as e (e.match_id)}
											<li class="d-flex flex-wrap align-items-center gap-2 py-1">
												<span class="text-muted">
													{$_('mannschaft.verlauf_runde', { values: { n: e.round } })}
												</span>
												{#if e.outcome}
													<Badge
														color={OUTCOME[e.outcome].color}
														title={$_(OUTCOME[e.outcome].full)}
														>{$_(OUTCOME[e.outcome].short)}</Badge
													>
												{/if}
												<span>{pair(e.set_points_for, e.set_points_against)}</span>
												{#if e.opponent_name}
													<span class="text-muted">
														{$_('mannschaft.verlauf_gegen', { values: { name: e.opponent_name } })}
													</span>
												{/if}
												<a href="/ligen/{leagueId}/match/{e.match_id}"
													>{$_('mannschaft.verlauf_details')}</a
												>
											</li>
										{/each}
									</ul>
								{/if}
							</td>
						</tr>
					{/if}
				{/each}
			</tbody>
		</table>
	</div>
	<p class="text-muted small mb-0">{$_('mannschaft.verlauf_hinweis')}</p>
{/if}
