<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import {
		publicApi,
		type PublicBracket,
		type BracketTeam,
		type BracketRund,
		type PublicVeranstaltung
	} from '$lib/api/public';
	import { Spinner, Icon } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';

	const PHASE_LABELS: Record<number, string> = { 2: 'Laufend', 3: 'Abgeschlossen' };
	const LS_SPORTJAHR = 'bracket_sportjahr';
	const MATCH_HEIGHT_REM = 4.5;
	const MATCH_GAP_REM = 1.25;

	interface Props {
		ligaId: number;
	}
	let { ligaId }: Props = $props();

	let veranstaltungen = $state<PublicVeranstaltung[]>([]);
	let selectedVaId = $state<number | null>(null);
	let bracket = $state<PublicBracket | null>(null);
	let loadingVa = $state(true);
	let loadingBracket = $state(false);

	const verfuegbareVeranstaltungen = $derived(
		veranstaltungen.filter((v) => v.phase === 2 || v.phase === 3)
	);
	const selectedVa = $derived(
		verfuegbareVeranstaltungen.find((v) => v.id === selectedVaId) ?? null
	);
	const sportjahre = $derived(
		[...new Set(verfuegbareVeranstaltungen.map((v) => v.sport_year))].sort((a, b) => b - a)
	);

	const columnHeightRem = $derived.by(() => {
		const n1 = bracket?.rounds[0]?.matches.length ?? 1;
		return n1 * MATCH_HEIGHT_REM + Math.max(0, n1 - 1) * MATCH_GAP_REM;
	});

	onMount(async () => {
		loadingVa = true;
		try {
			veranstaltungen = await publicApi.listVeranstaltungen(ligaId);
			const verfuegbar = veranstaltungen.filter((v) => v.phase === 2 || v.phase === 3);
			if (!verfuegbar.length) return;

			const storedSj = localStorage.getItem(LS_SPORTJAHR);
			const storedVa = storedSj
				? verfuegbar.find((v) => v.sport_year === Number(storedSj))
				: undefined;
			const laufend = verfuegbar.find((v) => v.phase === 2);
			selectedVaId = (storedVa ?? laufend ?? verfuegbar[0]).id;
		} catch (e) {
			toastFromError(e);
		} finally {
			loadingVa = false;
		}
	});

	$effect(() => {
		const vaId = selectedVaId;
		if (!vaId) {
			bracket = null;
			return;
		}
		loadBracket(vaId);
	});

	async function loadBracket(vaId: number) {
		loadingBracket = true;
		try {
			bracket = await publicApi.getBracket(ligaId, vaId);
		} catch (e) {
			toastFromError(e);
		} finally {
			loadingBracket = false;
		}
	}

	function onSportjahrChange(e: Event) {
		const sj = Number((e.target as HTMLSelectElement).value);
		localStorage.setItem(LS_SPORTJAHR, String(sj));
		const va = verfuegbareVeranstaltungen.find((v) => v.sport_year === sj);
		if (va) selectedVaId = va.id;
	}

	function teamLabel(team: BracketTeam): string {
		return team.team_name ?? team.placeholder ?? '–';
	}

	function score(team: BracketTeam): string | null {
		if (team.set_points === null) return null;
		return String(team.set_points);
	}

	// Striche zwischen den Runden: Verbindung A→B iff A kein F3 und B kein F3.
	// Spiel um Platz 3 wird aus HF-Verlierern gebildet (cross-bracket), kein Strich.
	function hasRightConnector(ri: number): boolean {
		if (!bracket) return false;
		const runden = bracket.rounds;
		if (ri >= runden.length - 1) return false;
		return !runden[ri].is_third_place_round && !runden[ri + 1].is_third_place_round;
	}

	function hasLeftConnector(ri: number): boolean {
		if (!bracket || ri === 0) return false;
		const runden = bracket.rounds;
		return !runden[ri].is_third_place_round && !runden[ri - 1].is_third_place_round;
	}

	// Vertikale Verbinder pro Begegnungspaar; Position passt exakt zur
	// Mitte der jeweils zwei Begegnungen dieser Runde (space-around-Layout).
	function connectorPairs(runde: BracketRund): { top: number; height: number }[] {
		const n = runde.matches.length;
		const pairs: { top: number; height: number }[] = [];
		for (let p = 0; p * 2 < n; p++) {
			pairs.push({ top: ((4 * p + 1) * 50) / n, height: 100 / n });
		}
		return pairs;
	}

	// Die Verbinderlinien werden rein positionell gezeichnet (Begegnung p*2/p*2+1 einer Runde
	// → Begegnung p der nächsten Runde) — das stimmt nur, solange der Spielplan dem Standard-
	// Turnierbaum entspricht. Bei einem abweichenden Custom-Spielplan (Issue #66/#67) kann die
	// tatsächliche Verkettung (bracket_parent_home_id/bracket_parent_away_id) davon abweichen;
	// dann würden die Linien falsche Paarungen suggerieren. Deshalb prüfen wir die reale
	// Verkettung gegen die positionelle Annahme und blenden die Linien komplett aus, statt sie
	// falsch darzustellen (Issue #68).
	function isStandardRouting(ri: number): boolean {
		if (!bracket) return true;
		const parent = bracket.rounds[ri];
		const child = bracket.rounds[ri + 1];
		if (!parent || !child) return true;
		return child.matches.every((m, ci) => {
			const a = parent.matches[ci * 2];
			const b = parent.matches[ci * 2 + 1];
			if (!a || !b) return false;
			const expected = new Set([a.match_id, b.match_id]);
			return (
				expected.has(m.bracket_parent_home_id ?? -1) && expected.has(m.bracket_parent_away_id ?? -1)
			);
		});
	}

	const hasAbweichenderTurnierbaum = $derived.by(() => {
		if (!bracket) return false;
		for (let ri = 0; ri < bracket.rounds.length - 1; ri++) {
			if (hasRightConnector(ri) && bracket.rounds[ri].matches.length % 2 === 0) {
				if (!isStandardRouting(ri)) return true;
			}
		}
		return false;
	});
</script>

{#if loadingVa}
	<div class="text-center py-5"><Spinner /></div>
{:else if !selectedVa}
	<p class="text-muted text-center py-5">
		<Icon name="calendar-x" class="d-block mx-auto mb-2 fs-3" />
		{$_('tabelle.no_veranstaltung')}
	</p>
{:else}
	<div class="d-flex flex-wrap gap-3 align-items-end mb-4">
		{#if sportjahre.length > 1}
			<div>
				<label class="form-label fw-semibold mb-1" for="bracket-sj-select">
					{$_('tabelle.sportjahr_label')}
				</label>
				<select
					id="bracket-sj-select"
					class="form-select form-select-sm"
					style="width:auto"
					value={selectedVa.sport_year}
					onchange={onSportjahrChange}
				>
					{#each sportjahre as sj (sj)}
						<option value={sj}>{sj}/{sj + 1}</option>
					{/each}
				</select>
			</div>
		{:else}
			<span class="fw-semibold">{selectedVa.sport_year}/{selectedVa.sport_year + 1}</span>
		{/if}

		<span
			class="badge"
			class:bg-success={selectedVa.phase === 2}
			class:bg-secondary={selectedVa.phase !== 2}
		>
			{PHASE_LABELS[selectedVa.phase] ?? ''}
		</span>
	</div>

	{#if loadingBracket}
		<div class="text-center py-5"><Spinner /></div>
	{:else if !bracket || bracket.rounds.length === 0}
		<p class="text-muted text-center py-5">{$_('bracket.keine_daten')}</p>
	{:else}
		{#if hasAbweichenderTurnierbaum}
			<div class="alert alert-info small mb-3">
				<Icon name="info-circle" class="me-1" />{$_('bracket.abweichender_turnierbaum')}
			</div>
		{/if}
		<div class="bracket-scroll">
			<div
				class="bracket-grid"
				style={`grid-template-columns: repeat(${bracket.rounds.length}, minmax(200px, 1fr));`}
			>
				{#each bracket.rounds as runde, ri (runde.number)}
					{@const rightConnector = hasRightConnector(ri)}
					{@const leftConnector = hasLeftConnector(ri)}
					<div class="bracket-column">
						<h3 class="bracket-round-title h6 text-center fw-semibold mb-3">{runde.label}</h3>
						<div class="bracket-matches" style={`height: ${columnHeightRem}rem;`}>
							{#each runde.matches as match (match.match_id)}
								<button
									type="button"
									class="bracket-match card border-0 shadow-sm w-100 text-start"
									class:bracket-match--right={rightConnector && !hasAbweichenderTurnierbaum}
									class:bracket-match--left={leftConnector && !hasAbweichenderTurnierbaum}
									onclick={() => goto(`/ligen/${ligaId}/match/${match.match_id}`)}
								>
									{#if match.shoot_off_pending}
										<div class="bracket-stechen-badge badge bg-warning text-dark">
											<Icon name="exclamation-triangle" class="me-1" />{$_(
												'bracket.stechen_ausstehend'
											)}
										</div>
									{/if}
									<div
										class="bracket-team d-flex justify-content-between align-items-center px-2 py-1"
										class:bracket-team--sieger={match.home.is_winner}
										class:bracket-team--placeholder={!match.home.team_name}
									>
										<span class="bracket-team-name text-truncate">{teamLabel(match.home)}</span>
										{#if score(match.home) !== null}
											<span class="bracket-team-score ms-2">{score(match.home)}</span>
										{/if}
									</div>
									<div
										class="bracket-team d-flex justify-content-between align-items-center px-2 py-1 border-top"
										class:bracket-team--sieger={match.away.is_winner}
										class:bracket-team--placeholder={!match.away.team_name}
									>
										<span class="bracket-team-name text-truncate">{teamLabel(match.away)}</span>
										{#if score(match.away) !== null}
											<span class="bracket-team-score ms-2">{score(match.away)}</span>
										{/if}
									</div>
								</button>
							{/each}
							{#if rightConnector && !hasAbweichenderTurnierbaum && runde.matches.length % 2 === 0}
								<div class="bracket-connectors">
									{#each connectorPairs(runde) as pair, pi (pi)}
										<div
											class="bracket-connector-line"
											style={`top:${pair.top}%; height:${pair.height}%;`}
										></div>
									{/each}
								</div>
							{/if}
						</div>
					</div>
				{/each}
			</div>
		</div>
	{/if}
{/if}

<style>
	.bracket-scroll {
		overflow-x: auto;
		-webkit-overflow-scrolling: touch;
		padding-bottom: 0.5rem;
	}
	.bracket-grid {
		display: grid;
		gap: 2rem;
		min-width: max-content;
	}
	.bracket-column {
		display: flex;
		flex-direction: column;
	}
	.bracket-matches {
		display: flex;
		flex-direction: column;
		justify-content: space-around;
		position: relative;
	}
	.bracket-match {
		display: block;
		position: relative;
		min-height: 4.5rem;
		border-radius: 0.5rem;
		cursor: pointer;
		background: var(--bs-body-bg);
		transition: box-shadow 0.15s ease;
	}
	.bracket-match:hover {
		box-shadow: 0 0.25rem 0.75rem rgba(0, 0, 0, 0.1) !important;
	}
	.bracket-match--right::after {
		content: '';
		position: absolute;
		top: 50%;
		right: -1rem;
		width: 1rem;
		height: 2px;
		background: var(--bs-border-color);
		transform: translateY(-1px);
	}
	.bracket-match--left::before {
		content: '';
		position: absolute;
		top: 50%;
		left: -1rem;
		width: 1rem;
		height: 2px;
		background: var(--bs-border-color);
		transform: translateY(-1px);
	}
	.bracket-connectors {
		position: absolute;
		top: 0;
		bottom: 0;
		right: -1rem;
		width: 0;
		pointer-events: none;
	}
	.bracket-connector-line {
		position: absolute;
		left: 0;
		width: 2px;
		background: var(--bs-border-color);
	}
	.bracket-stechen-badge {
		display: block;
		font-size: 0.7rem;
		text-align: center;
		border-radius: 0.5rem 0.5rem 0 0;
	}
	.bracket-team {
		font-size: 0.9rem;
		min-height: 2.25rem;
	}
	.bracket-team--sieger {
		font-weight: 700;
		color: var(--bs-success);
	}
	:global([data-bs-theme='dark']) .bracket-team--sieger {
		color: var(--bs-success-text-emphasis);
	}
	.bracket-team--placeholder {
		color: var(--bs-secondary-color);
		font-style: italic;
	}
	.bracket-team-name {
		min-width: 0;
	}
	.bracket-team-score {
		font-weight: 700;
		flex-shrink: 0;
	}
</style>
