<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount, onDestroy } from 'svelte';
	import { page } from '$app/stores';
	import { publicApi, type TabellenEintrag } from '$lib/api/public';

	const veranstaltungId = $derived(Number($page.params.veranstaltung_id));
	const ligaName = $derived($page.url.searchParams.get('liga') ?? '');

	let tabelle = $state<TabellenEintrag[]>([]);
	let loading = $state(true);
	let currentTime = $state('');

	let refreshInterval: ReturnType<typeof setInterval> | null = null;
	let clockInterval: ReturnType<typeof setInterval> | null = null;

	function updateClock() {
		const now = new Date();
		currentTime = now.toLocaleTimeString('de-DE', {
			hour: '2-digit',
			minute: '2-digit'
		});
	}

	async function loadTabelle() {
		try {
			tabelle = await publicApi.getTabelle(veranstaltungId);
		} catch {
			// Stille Fehlerbehandlung — nächster Refresh versucht es erneut
		} finally {
			loading = false;
		}
	}

	onMount(() => {
		updateClock();
		loadTabelle();

		clockInterval = setInterval(updateClock, 60000);
		refreshInterval = setInterval(loadTabelle, 1000);
	});

	onDestroy(() => {
		if (refreshInterval) clearInterval(refreshInterval);
		if (clockInterval) clearInterval(clockInterval);
	});
</script>

<svelte:head>
	<title>{ligaName || $_('beamer.title')} — Beamer</title>
</svelte:head>

<div class="beamer-page">
	<header class="beamer-header">
		<div class="beamer-liga">{ligaName || $_('beamer.title')}</div>
		<div class="beamer-time">{currentTime}</div>
	</header>

	<main class="beamer-main">
		{#if loading}
			<p class="beamer-status">{$_('beamer.loading')}</p>
		{:else if tabelle.length === 0}
			<p class="beamer-status">{$_('beamer.empty')}</p>
		{:else}
			<table class="beamer-table">
				<thead>
					<tr>
						<th class="col-pos">{$_('beamer.pos')}</th>
						<th class="col-mannschaft">{$_('beamer.mannschaft')}</th>
						<th class="col-mp">{$_('beamer.mp')}</th>
						<th class="col-sp">{$_('beamer.sp')}</th>
					</tr>
				</thead>
				<tbody>
					{#each tabelle as eintrag, i (eintrag.mannschaft_id)}
						<tr class:even={i % 2 === 1}>
							<td class="col-pos">{i + 1}</td>
							<td class="col-mannschaft">{eintrag.mannschaft_name}</td>
							<td class="col-mp">
								<span class="mp-value">{eintrag.matchpunkte}</span>
								<span class="mp-detail">({eintrag.matchpunkte}:{eintrag.matchpunkte_neg})</span>
							</td>
							<td class="col-sp" class:positive={eintrag.satzpunkte_netto >= 0} class:negative={eintrag.satzpunkte_netto < 0}>
								{eintrag.satzpunkte_netto >= 0 ? '+' : ''}{eintrag.satzpunkte_netto}
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		{/if}
	</main>
</div>

<style>
	:global(body) {
		margin: 0;
		padding: 0;
		background: #ffffff;
		overflow: hidden;
	}

	.beamer-page {
		display: flex;
		flex-direction: column;
		height: 100vh;
		padding: 2rem 3rem;
		box-sizing: border-box;
		background: #ffffff;
		color: #212529;
		font-family: 'Poppins', sans-serif;
	}

	/* ── Header ──────────────────────────────────────────────── */

	.beamer-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 1.5rem;
		padding-bottom: 1rem;
		border-bottom: 3px solid #0d6efd;
	}

	.beamer-liga {
		font-size: 2.4rem;
		font-weight: 700;
		color: #0d6efd;
		letter-spacing: 0.01em;
	}

	.beamer-time {
		font-size: 2.8rem;
		font-weight: 600;
		color: #212529;
		font-variant-numeric: tabular-nums;
		letter-spacing: 0.05em;
	}

	/* ── Tabelle ─────────────────────────────────────────────── */

	.beamer-main {
		flex: 1;
		overflow: hidden;
	}

	.beamer-status {
		text-align: center;
		font-size: 1.8rem;
		color: #6c757d;
		margin-top: 4rem;
	}

	.beamer-table {
		width: 100%;
		border-collapse: collapse;
		font-size: 1.7rem;
		color: #212529;
	}

	.beamer-table thead tr {
		border-bottom: 2px solid #dee2e6;
	}

	.beamer-table thead th {
		font-size: 1rem;
		font-weight: 700;
		text-transform: uppercase;
		letter-spacing: 0.08em;
		color: #6c757d;
		padding: 0.4rem 1rem;
	}

	.beamer-table tbody tr {
		border-bottom: 1px solid #dee2e6;
	}

	.beamer-table tbody tr.even {
		background: #f8f9fa;
	}

	.beamer-table tbody td {
		padding: 0.6rem 1rem;
		vertical-align: middle;
		color: #212529;
	}

	/* Spalten-Breiten */
	.col-pos      { width: 80px; text-align: center; font-weight: 700; color: #6c757d; }
	.col-mannschaft { text-align: left; font-weight: 600; }
	.col-mp       { width: 200px; text-align: right; }
	.col-sp       { width: 130px; text-align: right; font-weight: 700; }

	/* MP */
	.mp-value  { font-weight: 700; }
	.mp-detail { font-size: 1.1rem; color: #495057; margin-left: 0.3rem; }

	/* SP-Diff */
	.col-sp.positive { color: #198754; }
	.col-sp.negative { color: #dc3545; }
</style>
