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

	// Ringfarben der Scheibe: 10+9 gelb, 8+7 rot, 6+5 blau, 4+3 schwarz, 2+1 weiß, 0 = Fehl (grau)
	const RING_COLORS: Record<number, { bg: string; fg: string }> = {
		10: { bg: '#ffc107', fg: '#000' },
		9: { bg: '#ffc107', fg: '#000' },
		8: { bg: '#dc3545', fg: '#fff' },
		7: { bg: '#dc3545', fg: '#fff' },
		6: { bg: '#0d6efd', fg: '#fff' },
		5: { bg: '#0d6efd', fg: '#fff' },
		4: { bg: '#212529', fg: '#fff' },
		3: { bg: '#212529', fg: '#fff' },
		2: { bg: '#ffffff', fg: '#000' },
		1: { bg: '#ffffff', fg: '#000' },
		0: { bg: '#adb5bd', fg: '#000' }
	};

	function buildConfig(d: PublicShooterHitDistribution): ChartConfiguration {
		const css = getComputedStyle(document.documentElement);
		const textColor = css.getPropertyValue('--bs-body-color').trim() || '#212529';
		const gridColor = css.getPropertyValue('--bs-border-color').trim() || 'rgba(0, 0, 0, 0.1)';
		const accent = '#6c757d';
		return {
			type: 'radar',
			data: {
				labels: d.distribution.map((b) => String(b.ring)),
				datasets: [
					{
						label: $_('schuetze.treffer_anteil'),
						data: d.distribution.map((b) => b.share),
						borderColor: accent,
						backgroundColor: accent + '33',
						borderWidth: 2,
						pointBackgroundColor: d.distribution.map((b) => RING_COLORS[b.ring].bg),
						pointBorderColor: accent,
						pointBorderWidth: 1.5,
						pointRadius: 5,
						pointHoverRadius: 7
					}
				]
			},
			options: {
				responsive: true,
				maintainAspectRatio: true,
				scales: {
					r: {
						beginAtZero: true,
						ticks: { display: false, backdropColor: 'transparent' },
						grid: { color: gridColor },
						angleLines: { color: gridColor },
						pointLabels: { color: textColor, font: { weight: 'bold' } }
					}
				},
				plugins: {
					legend: { display: false },
					tooltip: {
						callbacks: {
							title: (items) => `${$_('schuetze.treffer_ring')} ${items[0].label}`,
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
		void theme.resolved;
		const chart = new Chart(canvas, buildConfig(data));
		return () => chart.destroy();
	});
</script>

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if !data || data.arrow_count === 0}
	<p class="text-muted mb-0">{$_('schuetze.treffer_keine')}</p>
{:else}
	<div class="d-flex flex-wrap align-items-center justify-content-center gap-3">
		<div
			role="img"
			aria-label={$_('schuetze.treffer_chart_label')}
			style="width: 230px; max-width: 100%;"
		>
			<canvas bind:this={canvas}></canvas>
		</div>
		<ul class="list-unstyled d-flex flex-wrap gap-1 mb-0" style="max-width: 260px;">
			{#each [...data.distribution].reverse() as b (b.ring)}
				<li
					class="badge border d-inline-flex gap-1 fw-normal"
					style="background-color: {RING_COLORS[b.ring].bg}; color: {RING_COLORS[b.ring].fg};"
					title="{$_('schuetze.treffer_ring')} {b.ring}: {b.count}"
				>
					<span class="fw-bold">{b.ring}</span>
					<span>{b.share.toFixed(1)} %</span>
				</li>
			{/each}
		</ul>
	</div>
	<p class="text-muted small text-center mt-2 mb-0">
		{$_('schuetze.treffer_pfeile', { values: { n: data.arrow_count } })}
	</p>
{/if}
