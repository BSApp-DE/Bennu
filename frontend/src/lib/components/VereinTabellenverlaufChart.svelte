<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Chart, type ChartConfiguration } from 'chart.js/auto';
	import type { VereinTabellenverlaufLiga } from '$lib/api/public';
	import { theme } from '$lib/stores/theme.svelte';

	interface Props {
		liga: VereinTabellenverlaufLiga;
	}
	let { liga }: Props = $props();

	let canvas = $state<HTMLCanvasElement | null>(null);

	const COLORS = ['#0d6efd', '#198754', '#dc3545', '#ffc107', '#6f42c1', '#fd7e14', '#20c997'];
	// Darkmode (Issue #109): hellere Linienfarben (Bootstrap-5.3-Dark-Palette), sonst zu wenig Kontrast.
	const COLORS_DARK = ['#6ea8fe', '#75b798', '#ea868f', '#ffda6a', '#a98eda', '#feb272', '#79dfc1'];

	function buildConfig(l: VereinTabellenverlaufLiga, dark: boolean): ChartConfiguration {
		// Chart.js zeichnet Achsen/Text/Gitter in festen Standardfarben (#666, rgba(0,0,0,.1)) — auf
		// dunklem Grund unlesbar bzw. unsichtbar. Farben daher aus den Bootstrap-Theme-Variablen.
		const css = getComputedStyle(document.documentElement);
		const textColor = css.getPropertyValue('--bs-body-color').trim() || '#212529';
		const gridColor = css.getPropertyValue('--bs-border-color').trim() || 'rgba(0, 0, 0, 0.1)';
		const palette = dark ? COLORS_DARK : COLORS;
		const datasets = l.series.map((serie, i) => ({
			label: serie.label,
			data: serie.points.map((p) => ({ x: p.day_number, y: p.rank })),
			borderColor: palette[i % palette.length],
			backgroundColor: palette[i % palette.length] + '22',
			borderWidth: 2,
			pointRadius: 4,
			pointHoverRadius: 6,
			tension: 0.1
		}));

		const allTags = [...new Set(l.series.flatMap((s) => s.points.map((p) => p.day_number)))].sort(
			(a, b) => a - b
		);
		const allPlacings = l.series.flatMap((s) => s.points.map((p) => p.rank));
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
						ticks: { stepSize: 1, color: textColor },
						grid: { color: gridColor },
						title: { display: true, text: $_('verein.verlauf_x_achse'), color: textColor }
					},
					y: {
						reverse: true,
						min: 1,
						max: maxPlatz,
						ticks: { stepSize: 1, color: textColor },
						grid: { color: gridColor },
						title: { display: true, text: $_('verein.verlauf_y_achse'), color: textColor }
					}
				},
				plugins: {
					legend: { display: l.series.length > 1, labels: { color: textColor } },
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
		// `theme.resolved` als Abhängigkeit: Diagramm bei Theme-Wechsel neu zeichnen.
		const chart = new Chart(canvas, buildConfig(liga, theme.resolved === 'dark'));
		return () => chart.destroy();
	});
</script>

<canvas bind:this={canvas} style="max-height: 280px;"></canvas>
