<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Alert, Spinner } from '@sveltestrap/sveltestrap';
	import { Chart, type ChartConfiguration } from 'chart.js/auto';
	import { publicApi, type PublicShooterFormCurve } from '$lib/api/public';
	import { theme } from '$lib/stores/theme.svelte';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		memberId: number;
		/** null = alle Saisons → Hinweis, kein API-Aufruf (eine Kurve gilt für genau eine Saison) */
		eventId: number | null;
	}
	let { memberId, eventId }: Props = $props();

	let data = $state<PublicShooterFormCurve | null>(null);
	let loading = $state(false);
	let canvas = $state<HTMLCanvasElement | null>(null);

	$effect(() => {
		const mid = memberId;
		const eid = eventId;
		data = null;
		if (eid === null) {
			loading = false;
			return;
		}
		let cancelled = false;
		loading = true;
		publicApi
			.getShooterFormCurve(mid, eid)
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

	function buildConfig(d: PublicShooterFormCurve, dark: boolean): ChartConfiguration {
		// Chart.js nutzt feste Standardfarben — aus den Bootstrap-Theme-Variablen überschreiben.
		const css = getComputedStyle(document.documentElement);
		const textColor = css.getPropertyValue('--bs-body-color').trim() || '#212529';
		const gridColor = css.getPropertyValue('--bs-border-color').trim() || 'rgba(0, 0, 0, 0.1)';
		const blue = dark ? '#6ea8fe' : '#0d6efd';
		const green = dark ? '#75b798' : '#198754';
		const gray = dark ? '#adb5bd' : '#6c757d';
		const labels = d.days.map((x) => `${x.day_number}`);
		return {
			type: 'line',
			data: {
				labels,
				datasets: [
					{
						label: $_('schuetze.formkurve_tag_schnitt'),
						data: d.days.map((x) => x.average),
						borderColor: blue,
						backgroundColor: blue + '22',
						borderWidth: 2,
						pointRadius: 4,
						tension: 0.1
					},
					{
						label: $_('schuetze.formkurve_gleitend'),
						data: d.days.map((x) => x.moving_average),
						borderColor: green,
						backgroundColor: green + '22',
						borderWidth: 2,
						pointRadius: 3,
						tension: 0.1
					},
					{
						label: $_('schuetze.formkurve_saison_schnitt'),
						data: d.days.map(() => d.season_average),
						borderColor: gray,
						borderWidth: 1.5,
						borderDash: [6, 4],
						pointRadius: 0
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
						title: { display: true, text: $_('schuetze.formkurve_x_achse'), color: textColor }
					},
					y: {
						min: 0,
						max: 10,
						ticks: { color: textColor },
						grid: { color: gridColor },
						title: { display: true, text: $_('schuetze.formkurve_y_achse'), color: textColor }
					}
				},
				plugins: {
					legend: { labels: { color: textColor } },
					tooltip: {
						callbacks: {
							title: (items) => {
								const day = d.days[items[0].dataIndex];
								return `${$_('schuetze.formkurve_tag')} ${day.day_number} (${fmtDate(day.date)})`;
							},
							label: (ctx) => `${ctx.dataset.label}: ${(ctx.parsed.y ?? 0).toFixed(2)}`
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

{#if eventId === null}
	<Alert color="info" class="mb-0">{$_('schuetze.formkurve_alle_saisons')}</Alert>
{:else if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if !data || data.days.length === 0}
	<p class="text-muted mb-0">{$_('schuetze.formkurve_keine')}</p>
{:else}
	<div role="img" aria-label={$_('schuetze.formkurve_chart_label')}>
		<canvas bind:this={canvas} style="max-height: 300px;"></canvas>
	</div>
	<div class="table-responsive mt-3">
		<table class="table table-sm table-striped table-hover mb-2">
			<thead>
				<tr>
					<th scope="col">{$_('schuetze.formkurve_tag')}</th>
					<th scope="col">{$_('schuetze.formkurve_datum')}</th>
					<th scope="col" class="text-end">{$_('schuetze.formkurve_passen')}</th>
					<th scope="col" class="text-end">{$_('schuetze.formkurve_tag_schnitt')}</th>
					<th scope="col" class="text-end">{$_('schuetze.formkurve_gleitend')}</th>
				</tr>
			</thead>
			<tbody>
				{#each data.days as day (day.match_day_id)}
					<tr>
						<td>{day.day_number}</td>
						<td>{fmtDate(day.date)}</td>
						<td class="text-end">{day.pass_count}</td>
						<td class="text-end">{day.average.toFixed(2)}</td>
						<td class="text-end">{day.moving_average.toFixed(2)}</td>
					</tr>
				{/each}
			</tbody>
			{#if data.season_average !== null}
				<tfoot>
					<tr>
						<th scope="row" colspan="3">{$_('schuetze.formkurve_saison_schnitt')}</th>
						<td class="text-end fw-bold" colspan="2">{data.season_average.toFixed(2)}</td>
					</tr>
				</tfoot>
			{/if}
		</table>
	</div>
	<p class="text-muted small mb-0">{$_('schuetze.formkurve_erklaerung')}</p>
{/if}
