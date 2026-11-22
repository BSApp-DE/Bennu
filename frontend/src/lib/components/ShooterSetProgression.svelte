<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Spinner } from '@sveltestrap/sveltestrap';
	import { Chart, type ChartConfiguration } from 'chart.js/auto';
	import { publicApi, type PublicShooterSetProgression } from '$lib/api/public';
	import { theme } from '$lib/stores/theme.svelte';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		memberId: number;
		/** null = alle Saisons */
		eventId: number | null;
	}
	let { memberId, eventId }: Props = $props();

	let data = $state<PublicShooterSetProgression | null>(null);
	let loading = $state(true);
	let canvas = $state<HTMLCanvasElement | null>(null);

	$effect(() => {
		const mid = memberId;
		const eid = eventId;
		let cancelled = false;
		loading = true;
		data = null;
		publicApi
			.getShooterSetProgression(mid, eid)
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

	const hasData = $derived(!!data && data.sets.some((s) => s.pass_count > 0));
	const fmt = (v: number | null) => (v === null ? '–' : v.toFixed(2));

	function buildConfig(d: PublicShooterSetProgression, dark: boolean): ChartConfiguration {
		// Chart.js nutzt feste Standardfarben — aus den Bootstrap-Theme-Variablen überschreiben.
		const css = getComputedStyle(document.documentElement);
		const textColor = css.getPropertyValue('--bs-body-color').trim() || '#212529';
		const gridColor = css.getPropertyValue('--bs-border-color').trim() || 'rgba(0, 0, 0, 0.1)';
		const blue = dark ? '#6ea8fe' : '#0d6efd';
		const gray = dark ? '#adb5bd' : '#6c757d';
		return {
			type: 'line',
			data: {
				labels: d.sets.map((s) => String(s.set_number)),
				datasets: [
					{
						label: $_('schuetze.satz_schnitt'),
						data: d.sets.map((s) => s.average),
						borderColor: blue,
						backgroundColor: blue + '22',
						borderWidth: 2,
						pointRadius: 4,
						tension: 0.1,
						spanGaps: false
					},
					{
						label: $_('schuetze.satz_gesamt'),
						data: d.sets.map(() => d.overall_average),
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
						title: { display: true, text: $_('schuetze.satz_x_achse'), color: textColor }
					},
					y: {
						min: 0,
						max: 10,
						ticks: { color: textColor },
						grid: { color: gridColor },
						title: { display: true, text: $_('schuetze.satz_y_achse'), color: textColor }
					}
				},
				plugins: {
					legend: { labels: { color: textColor } },
					tooltip: {
						callbacks: {
							title: (items) => `${$_('schuetze.satz_satz')} ${items[0].label}`,
							label: (ctx) => {
								const y = ctx.parsed.y;
								const text = y === null || y === undefined ? '–' : y.toFixed(2);
								return `${ctx.dataset.label}: ${text}`;
							},
							afterLabel: (ctx) =>
								ctx.datasetIndex === 0
									? `${$_('schuetze.satz_passen')}: ${d.sets[ctx.dataIndex].pass_count}`
									: ''
						}
					}
				}
			}
		};
	}

	$effect(() => {
		if (!canvas || !data || !hasData) return;
		// `theme.resolved` als Abhängigkeit: Diagramm bei Theme-Wechsel neu zeichnen.
		const chart = new Chart(canvas, buildConfig(data, theme.resolved === 'dark'));
		return () => chart.destroy();
	});
</script>

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if !data || !hasData}
	<p class="text-muted mb-0">{$_('schuetze.satz_keine')}</p>
{:else}
	<div role="img" aria-label={$_('schuetze.satz_chart_label')}>
		<canvas bind:this={canvas} style="max-height: 280px;"></canvas>
	</div>
	<div class="table-responsive mt-3">
		<table class="table table-sm table-striped table-hover mb-2">
			<thead>
				<tr>
					<th scope="col">{$_('schuetze.satz_satz')}</th>
					<th scope="col" class="text-end">{$_('schuetze.satz_passen')}</th>
					<th scope="col" class="text-end">{$_('schuetze.satz_schnitt')}</th>
				</tr>
			</thead>
			<tbody>
				{#each data.sets as s (s.set_number)}
					<tr>
						<td>{s.set_number}</td>
						<td class="text-end">{s.pass_count}</td>
						<td class="text-end">{fmt(s.average)}</td>
					</tr>
				{/each}
			</tbody>
			<tfoot>
				<tr>
					<th scope="row" colspan="2">{$_('schuetze.satz_gesamt')}</th>
					<td class="text-end fw-bold">{fmt(data.overall_average)}</td>
				</tr>
			</tfoot>
		</table>
	</div>
	<p class="text-muted small mb-0">{$_('schuetze.satz_hinweis')}</p>
{/if}
