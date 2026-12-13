<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { startPolling, withTimeout } from '$lib/utils/polling';
	import { page } from '$app/stores';
	import { goto, afterNavigate } from '$app/navigation';
	import {
		publicApi,
		type PublicMatchDetail,
		type PublicMatchSatzchance,
		type MatchTeam
	} from '$lib/api/public';
	import MatchSatzchance from '$lib/components/MatchSatzchance.svelte';
	import TeamForecast from '$lib/components/TeamForecast.svelte';
	import { Container, Spinner, Icon } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';

	let ligaId = $derived(Number($page.params.liga_id));
	let matchId = $derived(Number($page.params.match_id));

	const POLL_INTERVAL_MS = 30_000;
	const REQUEST_TIMEOUT_MS = 10_000;

	let match = $state<PublicMatchDetail | null>(null);
	let satzchance = $state<PublicMatchSatzchance | null>(null);
	let loading = $state(true);

	// Kam der Nutzer aus der App (z. B. Ligaübersicht mit Reiter Ergebnisse), führt „Zurück" per
	// Browser-Verlauf exakt dorthin. Bei Direktaufruf/Link von außen: Ergebnisse-Reiter der Liga.
	let cameFromApp = $state(false);
	afterNavigate((nav) => {
		cameFromApp = nav.from !== null && nav.from !== undefined;
	});

	function goBack() {
		if (cameFromApp) history.back();
		// eslint-disable-next-line svelte/no-navigation-without-resolve
		else goto(`/ligen/${ligaId}?tab=ergebnisse`);
	}

	// Zur vorherigen/nächsten Begegnung des Wettkampftags. replaceState: der Verlaufseintrag der
	// Begegnung wird ersetzt, damit „Zurück" weiterhin zur Ergebnisliste führt (nicht zur Vorgängerin).
	function goToMatch(id: number | null | undefined) {
		if (id === null || id === undefined) return;
		// eslint-disable-next-line svelte/no-navigation-without-resolve
		goto(`/ligen/${ligaId}/match/${id}`, { replaceState: true });
	}

	// Ergebnisse, Pfeilwerte und Satzchance werden immer gemeinsam geladen, damit die Seite
	// zu jedem Zeitpunkt einen konsistenten Stand zeigt. Gibt zurück, ob weiter gepollt wird.
	async function refresh(id: number, isStale: () => boolean): Promise<boolean> {
		const [detail, chance] = await withTimeout(
			Promise.all([
				publicApi.getMatchDetail(id),
				publicApi.getMatchSatzchance(id).catch(() => undefined)
			]),
			REQUEST_TIMEOUT_MS
		);
		if (isStale()) return false;
		match = detail;
		if (chance !== undefined) satzchance = chance; // Fehler der Schätzung: letzter Stand bleibt
		return satzchance?.running === true;
	}

	// Lädt bei jedem Wechsel der Begegnung neu (Vor/Zurück bleibt auf derselben Route, die Seite
	// wird nicht neu gemountet → State zuerst zurücksetzen, Polling neu starten).
	$effect(() => {
		const id = matchId;
		let stopPolling: (() => void) | null = null;
		let destroyed = false;
		match = null;
		satzchance = null;
		loading = true;
		(async () => {
			try {
				const running = await refresh(id, () => destroyed);
				if (running && !destroyed) {
					// Folge-Aufrufe: Fehler/Timeouts lassen den letzten Stand still stehen
					stopPolling = startPolling(async () => {
						try {
							return await refresh(id, () => destroyed);
						} catch {
							return true;
						}
					}, POLL_INTERVAL_MS);
				}
			} catch (e: unknown) {
				if (!destroyed) toastFromError(e);
			} finally {
				if (!destroyed) loading = false;
			}
		})();
		return () => {
			destroyed = true;
			stopPolling?.();
		};
	});

	function val(n: number | null | undefined): string {
		return n !== null && n !== undefined ? String(n) : '–';
	}

	function satzSumme(team: MatchTeam, idx: number): string {
		const v = team.sets[idx];
		return v !== null && v !== undefined ? String(v) : '–';
	}

	// Neutral: jede Zahl einzeln eingefärbt (Sieg grün, Niederlage rot, Gleichstand/offen grau)
	function mpColor(own: MatchTeam, other: MatchTeam): string {
		if (own.match_points === null || other.match_points === null) return 'bg-secondary';
		if (own.match_points > other.match_points) return 'bg-success';
		return own.match_points < other.match_points ? 'bg-danger' : 'bg-secondary';
	}

	function hatStrafpunkte(team: MatchTeam): boolean {
		return team.penalty_points.some((s) => s > 0);
	}
</script>

<svelte:head>
	{#if match}
		<title
			>{$_('match_detail.title', { values: { nr: match.round, beg: match.pairing } })} – BSApp - Bennu</title
		>
	{:else}
		<title>Match – BSApp - Bennu</title>
	{/if}
</svelte:head>

<Container xl class="py-4">
	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if !match}
		<p class="text-muted text-center py-4">{$_('match_detail.not_found')}</p>
	{:else}
		<div class="d-flex justify-content-between align-items-center gap-2 mb-3">
			<button type="button" class="btn btn-outline-secondary btn-sm" onclick={goBack}>
				<Icon name="arrow-left" class="me-1" />{$_('match_detail.zurueck')}
			</button>
			<div class="btn-group btn-group-sm">
				<button
					type="button"
					class="btn btn-outline-secondary"
					disabled={match.previous_match_id == null}
					onclick={() => goToMatch(match?.previous_match_id)}
				>
					<Icon name="chevron-left" class="me-1" />{$_('match_detail.vorheriges')}
				</button>
				<button
					type="button"
					class="btn btn-outline-secondary"
					disabled={match.next_match_id == null}
					onclick={() => goToMatch(match?.next_match_id)}
				>
					{$_('match_detail.naechstes')}<Icon name="chevron-right" class="ms-1" />
				</button>
			</div>
		</div>
		<!-- Header -->
		<h2 class="mb-1 fw-semibold">
			{$_('match_detail.title', { values: { nr: match.round, beg: match.pairing } })}
		</h2>
		<p class="text-muted mb-4 small">
			<Icon name="trophy" class="me-1" />{match.league_name}
			&nbsp;·&nbsp;
			<Icon name="calendar3" class="me-1" />{match.date}
			&nbsp;·&nbsp;
			{$_('match_detail.wettkampftag')}
			{match.match_day_number}
		</p>

		<!-- Ergebnis-Übersicht -->
		<div class="card shadow-sm border-0 mb-4">
			<div class="card-body">
				<div class="d-flex align-items-center justify-content-center gap-4 flex-wrap py-2">
					<!-- Scheibe 1 (heim) -->
					<div class="text-center" style="min-width: 140px;">
						<div class="fw-semibold">{match.home.team_name ?? '–'}</div>
						<div class="text-muted small">
							{$_('match_detail.section_scheibe', { values: { nr: match.home.target_number } })}
						</div>
					</div>

					<!-- Sätze + Punkte -->
					<div class="text-center">
						<div class="d-flex align-items-center gap-2 mb-1 justify-content-center">
							{#each [0, 1, 2, 3, 4] as i (i)}
								<span
									class="badge bg-secondary-subtle text-secondary-emphasis"
									style="min-width:32px;"
								>
									{satzSumme(match.home, i)}:{satzSumme(match.away, i)}
								</span>
							{/each}
						</div>
						<div class="d-flex align-items-center gap-3 justify-content-center">
							<span class="fs-4 fw-bold">
								{val(match.home.set_points)}:{val(match.away.set_points)}
							</span>
							<span
								class="fs-6"
								aria-label="{val(match.home.match_points)}:{val(match.away.match_points)} MP"
							>
								<span class="badge fs-6 {mpColor(match.home, match.away)}"
									>{val(match.home.match_points)}</span
								>
								:
								<span class="badge fs-6 {mpColor(match.away, match.home)}"
									>{val(match.away.match_points)}</span
								>
								MP
							</span>
						</div>
					</div>

					<!-- Scheibe 2 (gast) -->
					<div class="text-center" style="min-width: 140px;">
						<div class="fw-semibold">{match.away.team_name ?? '–'}</div>
						<div class="text-muted small">
							{$_('match_detail.section_scheibe', { values: { nr: match.away.target_number } })}
						</div>
					</div>
				</div>
			</div>
		</div>

		<!-- Schützen-Tabellen nebeneinander -->
		<div class="row g-4">
			{#each [match.home, match.away] as team (team.target_number)}
				<div class="col-12 col-lg-6">
					<div class="card h-100">
						<div class="card-header fw-semibold">
							<Icon name="bullseye" class="me-1" />
							{$_('match_detail.section_scheibe', { values: { nr: team.target_number } })}
							{#if team.team_name}
								<span class="text-muted fw-normal small ms-1">– {team.team_name}</span>
							{/if}
						</div>
						<div class="card-body p-0">
							{#if team.shooters.length === 0}
								<p class="text-muted small m-3">–</p>
							{:else}
								<div class="table-responsive">
									<table class="table table-striped table-hover align-middle small mb-0">
										<thead>
											<tr>
												<th class="text-center">{$_('match_detail.col_rueckennummer')}</th>
												<th>{$_('match_detail.col_name')}</th>
												{#each [1, 2, 3, 4, 5] as n (n)}
													<th class="text-center" colspan="2"
														>{$_('match_detail.col_satz', { values: { n } })}</th
													>
												{/each}
												<th class="text-center">{$_('match_detail.col_schnitt')}</th>
											</tr>
											<tr class="table-secondary text-muted" style="font-size:0.7rem;">
												<th></th>
												<th></th>
												{#each [1, 2, 3, 4, 5] as _i (_i)}
													<th class="text-center">{$_('match_detail.col_pfeil1')}</th>
													<th class="text-center">{$_('match_detail.col_pfeil2')}</th>
												{/each}
												<th></th>
											</tr>
										</thead>
										<tbody>
											{#each team.shooters as s (s.member_id)}
												<tr>
													<td class="text-center text-muted">{val(s.back_number)}</td>
													<td class="fw-semibold">{s.name}</td>
													{#each s.volleys as p, i (i)}
														<td class="text-center">{val(p.arrow1)}</td>
														<td class="text-center">{val(p.arrow2)}</td>
													{/each}
													<td class="text-center fw-semibold text-primary">{val(s.average)}</td>
												</tr>
											{/each}
											{#if hatStrafpunkte(team)}
												<tr class="table-danger text-danger">
													<td class="text-center"><Icon name="exclamation-triangle" /></td>
													<td class="fw-semibold">{$_('match_detail.strafpunkte_zeile')}</td>
													{#each team.penalty_points as sp, i (i)}
														<td class="text-center fw-semibold" colspan="2">
															{sp > 0 ? `-${sp}` : ''}
														</td>
													{/each}
													<td></td>
												</tr>
											{/if}
										</tbody>
									</table>
								</div>
							{/if}
						</div>
					</div>
				</div>
			{/each}
		</div>

		<MatchSatzchance
			data={satzchance}
			homeName={match.home.team_name ?? '–'}
			awayName={match.away.team_name ?? '–'}
		/>

		{#if match.home.team_id !== null && match.away.team_id !== null}
			<div class="card shadow-sm border-0 mt-4">
				<div class="card-body pt-0">
					<TeamForecast
						teamId={match.home.team_id}
						opponentId={match.away.team_id}
						teamName={match.home.team_name ?? ''}
						opponentName={match.away.team_name ?? ''}
						matchContext
					/>
				</div>
			</div>
		{/if}
	{/if}
</Container>
