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
	let mainEl = $state<HTMLElement | null>(null);
	let fontSize = $state('1.5rem');

	// Bug #134: Polling sequentiell (nächster Abruf erst nach Abschluss des vorigen), mit
	// Request-Timeout, Backoff bei Fehlern und automatischem Reload nach Dauerausfall.
	const POLL_MS = 5000;
	const REQUEST_TIMEOUT_MS = 15000;
	const MAX_BACKOFF_MS = 30000;
	const RELOAD_AFTER_MS = 10 * 60 * 1000;

	let offline = $state(false);
	let pollTimer: ReturnType<typeof setTimeout> | null = null;
	let clockInterval: ReturnType<typeof setInterval> | null = null;
	let destroyed = false;
	let failures = 0;
	let firstFailureAt: number | null = null;

	function updateClock() {
		const now = new Date();
		currentTime = now.toLocaleTimeString('de-DE', {
			hour: '2-digit',
			minute: '2-digit'
		});
	}

	function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
		return new Promise<T>((resolve, reject) => {
			const t = setTimeout(() => reject(new Error('timeout')), ms);
			promise.then(
				(v) => {
					clearTimeout(t);
					resolve(v);
				},
				(e) => {
					clearTimeout(t);
					reject(e);
				}
			);
		});
	}

	async function loadTabelle() {
		try {
			tabelle = await withTimeout(publicApi.getTabelle(veranstaltungId), REQUEST_TIMEOUT_MS);
			failures = 0;
			firstFailureAt = null;
			offline = false;
		} catch {
			// Letzte gültige Tabelle bleibt sichtbar; nur Hinweis + Backoff
			failures += 1;
			firstFailureAt ??= Date.now();
			offline = true;
			if (Date.now() - firstFailureAt >= RELOAD_AFTER_MS) {
				// Dauerausfall: Seite komplett neu laden
				location.reload();
			}
		} finally {
			loading = false;
		}
	}

	async function pollLoop() {
		await loadTabelle();
		if (destroyed) return;
		const delay =
			failures === 0 ? POLL_MS : Math.min(MAX_BACKOFF_MS, POLL_MS * 2 ** Math.min(failures, 4));
		pollTimer = setTimeout(pollLoop, delay);
	}

	// Schriftgröße dynamisch berechnen: verfügbare Höhe / (Zeilen + Thead-Anteil) × Faktor
	$effect(() => {
		if (!mainEl || tabelle.length === 0) return;
		const h = mainEl.clientHeight;
		const fs = Math.floor((h / (tabelle.length + 1.5)) * 0.58);
		fontSize = `${Math.max(14, fs)}px`;

		const ro = new ResizeObserver(() => {
			const h2 = mainEl!.clientHeight;
			const fs2 = Math.floor((h2 / (tabelle.length + 1.5)) * 0.58);
			fontSize = `${Math.max(14, fs2)}px`;
		});
		ro.observe(mainEl);
		return () => ro.disconnect();
	});

	onMount(() => {
		updateClock();
		pollLoop();
		clockInterval = setInterval(updateClock, 60000);
	});

	onDestroy(() => {
		destroyed = true;
		if (pollTimer) clearTimeout(pollTimer);
		if (clockInterval) clearInterval(clockInterval);
	});
</script>

<svelte:head>
	<title>{ligaName || $_('beamer.title')} — Beamer</title>
</svelte:head>

<div class="beamer-page">
	<header class="beamer-header">
		<div class="beamer-liga">{ligaName || $_('beamer.title')}</div>
		<div class="beamer-time">
			{#if offline}<span class="beamer-offline" title={$_('beamer.offline')}>⚠</span>{/if}
			{currentTime}
		</div>
	</header>

	<div class="beamer-main" bind:this={mainEl}>
		{#if loading}
			<p class="beamer-status">{$_('beamer.loading')}</p>
		{:else if tabelle.length === 0}
			<p class="beamer-status">{$_('beamer.empty')}</p>
		{:else}
			<table class="beamer-table" style="font-size: {fontSize}">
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
	</div>
</div>

<style>
	:global(body) {
		margin: 0;
		padding: 0;
		background: var(--bs-body-bg);
		overflow: hidden;
	}

	.beamer-page {
		display: flex;
		flex-direction: column;
		height: 100vh;
		padding: clamp(0.75rem, 2vh, 2rem) clamp(1rem, 3vw, 3rem);
		box-sizing: border-box;
		background: var(--bs-body-bg);
		color: var(--bs-body-color);
		font-family: 'Poppins', sans-serif;
	}

	/* ── Header ──────────────────────────────────────────────── */

	.beamer-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		flex-shrink: 0;
		padding-bottom: clamp(0.4rem, 1vh, 1rem);
		margin-bottom: clamp(0.4rem, 1vh, 1rem);
		border-bottom: 3px solid var(--bs-primary);
	}

	.beamer-liga {
		font-size: clamp(1.4rem, 4.5vh, 3.5rem);
		font-weight: 700;
		color: var(--bs-link-color);
		letter-spacing: 0.01em;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.beamer-offline {
		color: var(--bs-warning);
		margin-right: 0.5em;
	}

	.beamer-time {
		font-size: clamp(1.4rem, 4.5vh, 3.5rem);
		font-weight: 600;
		color: var(--bs-body-color);
		font-variant-numeric: tabular-nums;
		letter-spacing: 0.05em;
		flex-shrink: 0;
		margin-left: 2rem;
	}

	/* ── Tabelle ─────────────────────────────────────────────── */

	.beamer-main {
		flex: 1;
		min-height: 0;
		padding-bottom: clamp(0.5rem, 1.5vh, 1.5rem);
	}

	.beamer-status {
		text-align: center;
		font-size: 2rem;
		color: var(--bs-secondary-color);
		margin-top: 4rem;
	}

	.beamer-table {
		width: 100%;
		border-collapse: collapse;
		table-layout: fixed;
		/* font-size wird per inline-style gesetzt */
	}

	.beamer-table thead tr {
		border-bottom: 2px solid var(--bs-border-color);
	}

	.beamer-table thead th {
		font-size: 0.55em;
		font-weight: 700;
		text-transform: uppercase;
		letter-spacing: 0.08em;
		color: var(--bs-secondary-color);
		padding: 0.3em 0.6rem;
	}

	.beamer-table tbody tr {
		border-bottom: 1px solid var(--bs-border-color);
		line-height: 1.4;
	}

	.beamer-table tbody tr.even {
		background: var(--bs-tertiary-bg);
	}

	.beamer-table tbody td {
		padding: 0.2em 0.6rem;
		vertical-align: middle;
		color: var(--bs-body-color);
		overflow: hidden;
		white-space: nowrap;
		text-overflow: ellipsis;
	}

	/* Spalten-Breiten */
	.col-pos        { width: 7%;  text-align: center; font-weight: 700; color: var(--bs-secondary-color); }
	.col-mannschaft { text-align: left; font-weight: 600; }
	.col-mp         { width: 20%; text-align: right; }
	.col-sp         { width: 12%; text-align: right; font-weight: 700; }

	/* MP */
	.mp-value  { font-weight: 700; }
	.mp-detail { font-size: 0.65em; color: var(--bs-secondary-color); margin-left: 0.3rem; }

	/* SP-Diff */
	.col-sp.positive { color: var(--bs-success); }
	.col-sp.negative { color: var(--bs-danger); }
	:global([data-bs-theme='dark']) .col-sp.positive { color: var(--bs-success-text-emphasis); }
	:global([data-bs-theme='dark']) .col-sp.negative { color: var(--bs-danger-text-emphasis); }
</style>
