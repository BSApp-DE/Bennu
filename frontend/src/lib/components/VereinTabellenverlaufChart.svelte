<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Chart, type ChartConfiguration } from 'chart.js/auto';
	import type { VereinTabellenverlaufLiga } from '$lib/api/public';

	interface Props {
		liga: VereinTabellenverlaufLiga;
	}
	let { liga }: Props = $props();

	let canvas = $state<HTMLCanvasElement | null>(null);

	const COLORS = ['#0d6efd', '#198754', '#dc3545', '#ffc107', '#6f42c1', '#fd7e14', '#20c997'];

	function buildConfig(l: VereinTabellenverlaufLiga): ChartConfiguration {
		const datasets = l.serien.map((serie, i) => ({
			label: serie.label,
			data: serie.punkte.map((p) => ({ x: p.tag, y: p.platz })),
			borderColor: COLORS[i % COLORS.length],
			backgroundColor: COLORS[i % COLORS.length] + '22',
			borderWidth: 2,
			pointRadius: 4,
			pointHoverRadius: 6,
			tension: 0.1
		}));

		const allTags = [...new Set(l.serien.flatMap((s) => s.punkte.map((p) => p.tag)))].sort(
			(a, b) => a - b
		);
		const allPlacings = l.serien.flatMap((s) => s.punkte.map((p) => p.platz));
		const maxPlatz = allPlacings.length ? Math.max(...allPlacings) : 8;

		return {
			type: 'line',
			data: { datasets },
			options: {
				responsive: true,
				maintainAspectRatio: true,
				scales: {
					x: {
						type: 'linear',
						min: Math.min(...allTags, 1),
						max: Math.max(...allTags, 1),
						ticks: { stepSize: 1 },
						title: { display: true, text: $_('verein.verlauf_x_achse') }
					},
					y: {
						reverse: true,
						min: 1,
						max: maxPlatz,
						ticks: { stepSize: 1 },
						title: { display: true, text: $_('verein.verlauf_y_achse') }
					}
				},
				plugins: {
					legend: { display: l.serien.length > 1 },
					tooltip: {
						callbacks: {
							label: (ctx) =>
								`${ctx.dataset.label}: ${$_('verein.verlauf_platz', { values: { n: ctx.parsed.y } })}`
						}
					}
				}
			}
		};
	}

	$effect(() => {
		if (!canvas) return;
		const chart = new Chart(canvas, buildConfig(liga));
		return () => chart.destroy();
	});
</script>

<canvas bind:this={canvas} style="max-height: 280px;"></canvas>
