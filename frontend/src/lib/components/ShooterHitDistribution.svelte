<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Spinner } from '@sveltestrap/sveltestrap';
	import { Chart, type ChartConfiguration } from 'chart.js/auto';
	import { publicApi, type PublicShooterHitDistribution } from '$lib/api/public';
	import { theme } from '$lib/stores/theme.svelte';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		memberId: number;
		/** null = alle Saisons */
		eventId: number | null;
	}
	let { memberId, eventId }: Props = $props();

	let data = $state<PublicShooterHitDistribution | null>(null);
	let loading = $state(true);
	let canvas = $state<HTMLCanvasElement | null>(null);

	$effect(() => {
		const mid = memberId;
		const eid = eventId;
		let cancelled = false;
		loading = true;
		data = null;
		publicApi
			.getShooterHitDistribution(mid, eid)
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

	function buildConfig(d: PublicShooterHitDistribution, dark: boolean): ChartConfiguration {
		const css = getComputedStyle(document.documentElement);
		const textColor = css.getPropertyValue('--bs-body-color').trim() || '#212529';
		const gridColor = css.getPropertyValue('--bs-border-color').trim() || 'rgba(0, 0, 0, 0.1)';
		return {
			type: 'bar',
			data: {
				labels: d.distribution.map((b) => String(b.ring)),
				datasets: [
					{
						label: $_('schuetze.treffer_anteil'),
						data: d.distribution.map((b) => b.share),
						backgroundColor: dark ? '#6ea8fe' : '#0d6efd'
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
						title: { display: true, text: $_('schuetze.treffer_ring'), color: textColor }
					},
					y: {
						beginAtZero: true,
						ticks: { color: textColor },
						grid: { color: gridColor },
						title: { display: true, text: $_('schuetze.treffer_y_achse'), color: textColor }
					}
				},
				plugins: {
					legend: { display: false },
					tooltip: {
						callbacks: {
							label: (ctx) => {
								const b = d.distribution[ctx.dataIndex];
								return `${b.count} (${b.share.toFixed(1)} %)`;
							}
						}
					}
				}
			}
		};
	}

	$effect(() => {
		if (!canvas || !data || data.arrow_count === 0) return;
		// `theme.resolved` als Abhängigkeit: Diagramm bei Theme-Wechsel neu zeichnen.
		const chart = new Chart(canvas, buildConfig(data, theme.resolved === 'dark'));
		return () => chart.destroy();
	});
</script>

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if !data || data.arrow_count === 0}
	<p class="text-muted mb-0">{$_('schuetze.treffer_keine')}</p>
{:else}
	<div role="img" aria-label={$_('schuetze.treffer_chart_label')}>
		<canvas bind:this={canvas} style="max-height: 280px;"></canvas>
	</div>
	<p class="text-muted small mt-2 mb-2">
		{$_('schuetze.treffer_pfeile', { values: { n: data.arrow_count } })}
	</p>
	<div class="table-responsive">
		<table class="table table-striped table-hover table-sm mb-0">
			<thead class="table-light">
				<tr>
					<th>{$_('schuetze.treffer_ring')}</th>
					<th class="text-end">{$_('schuetze.treffer_anzahl')}</th>
					<th class="text-end">{$_('schuetze.treffer_anteil')}</th>
				</tr>
			</thead>
			<tbody>
				{#each data.distribution as b (b.ring)}
					<tr>
						<td>{b.ring}</td>
						<td class="text-end">{b.count}</td>
						<td class="text-end">{b.share.toFixed(1)} %</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{/if}
