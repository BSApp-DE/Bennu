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
			minute: '2-digit',
			second: '2-digit'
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

		clockInterval = setInterval(updateClock, 1000);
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
	<!-- Header -->
	<header class="beamer-header">
		<div class="beamer-liga">{ligaName || $_('beamer.title')}</div>
		<div class="beamer-time">{currentTime}</div>
	</header>

	<!-- Tabelle -->
	<main class="beamer-main">
		{#if loading}
			<p class="beamer-loading">{$_('beamer.loading')}</p>
		{:else if tabelle.length === 0}
			<p class="beamer-empty">{$_('beamer.empty')}</p>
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
						<tr class:top3={i < 3}>
							<td class="col-pos">
								{#if i === 0}
									<span class="medal gold">1</span>
								{:else if i === 1}
									<span class="medal silver">2</span>
								{:else if i === 2}
									<span class="medal bronze">3</span>
								{:else}
									{i + 1}
								{/if}
							</td>
							<td class="col-mannschaft">
								<span class="mannschaft-name">{eintrag.mannschaft_name}</span>
								<span class="verein-name">{eintrag.verein_name}</span>
							</td>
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
		background: #0d1117;
		color: #e6edf3;
		font-family: 'Poppins', sans-serif;
		overflow: hidden;
	}

	.beamer-page {
		display: flex;
		flex-direction: column;
		height: 100vh;
		padding: 2rem 3rem;
		box-sizing: border-box;
		background: linear-gradient(160deg, #0d1117 0%, #161b22 100%);
	}

	/* ── Header ──────────────────────────────────────────────── */

	.beamer-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 2rem;
		padding-bottom: 1rem;
		border-bottom: 2px solid #30363d;
	}

	.beamer-liga {
		font-size: 2.4rem;
		font-weight: 700;
		color: #58a6ff;
		letter-spacing: 0.02em;
	}

	.beamer-time {
		font-size: 2.8rem;
		font-weight: 600;
		color: #e6edf3;
		font-variant-numeric: tabular-nums;
		letter-spacing: 0.05em;
	}

	/* ── Tabelle ─────────────────────────────────────────────── */

	.beamer-main {
		flex: 1;
		overflow: hidden;
	}

	.beamer-loading,
	.beamer-empty {
		text-align: center;
		font-size: 1.8rem;
		color: #8b949e;
		margin-top: 4rem;
	}

	.beamer-table {
		width: 100%;
		border-collapse: collapse;
		font-size: 1.7rem;
	}

	.beamer-table thead th {
		font-size: 1.1rem;
		font-weight: 600;
		text-transform: uppercase;
		letter-spacing: 0.08em;
		color: #8b949e;
		padding: 0.5rem 1rem;
		border-bottom: 1px solid #30363d;
	}

	.beamer-table tbody tr {
		border-bottom: 1px solid #21262d;
		transition: background 0.2s;
	}

	.beamer-table tbody tr.top3 {
		background: rgba(88, 166, 255, 0.06);
	}

	.beamer-table tbody td {
		padding: 0.65rem 1rem;
		vertical-align: middle;
	}

	/* Spalten-Breiten */
	.col-pos { width: 80px; text-align: center; font-weight: 700; color: #8b949e; }
	.col-mannschaft { text-align: left; }
	.col-mp { width: 180px; text-align: right; }
	.col-sp { width: 120px; text-align: right; font-weight: 700; }

	/* Medaillen */
	.medal {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		width: 2.2rem;
		height: 2.2rem;
		border-radius: 50%;
		font-weight: 800;
		font-size: 1.1rem;
	}
	.medal.gold   { background: #d4a017; color: #0d1117; }
	.medal.silver { background: #8b949e; color: #0d1117; }
	.medal.bronze { background: #b87333; color: #0d1117; }

	/* Mannschafts-Name */
	.mannschaft-name {
		font-weight: 600;
		display: inline;
	}
	.verein-name {
		font-size: 1.1rem;
		color: #8b949e;
		margin-left: 0.6rem;
	}

	/* MP */
	.mp-value {
		font-weight: 700;
	}
	.mp-detail {
		font-size: 1.1rem;
		color: #8b949e;
		margin-left: 0.3rem;
	}

	/* SP */
	.col-sp.positive { color: #3fb950; }
	.col-sp.negative { color: #f85149; }
</style>
