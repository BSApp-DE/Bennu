<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { publicApi, type PublicMatchDetail, type MatchTeam } from '$lib/api/public';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import { Spinner, Icon } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';

	let ligaId = $derived(Number($page.params.liga_id));
	let matchId = $derived(Number($page.params.match_id));

	let match = $state<PublicMatchDetail | null>(null);
	let loading = $state(true);

	onMount(async () => {
		try {
			match = await publicApi.getMatchDetail(matchId);
		} catch (e: unknown) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});

	function val(n: number | null | undefined): string {
		return n !== null && n !== undefined ? String(n) : '–';
	}

	function satzSumme(team: MatchTeam, idx: number): string {
		const v = team.saetze[idx];
		return v !== null && v !== undefined ? String(v) : '–';
	}
</script>

<svelte:head>
	{#if match}
		<title>{$_('match_detail.title', { values: { nr: match.nr, beg: match.begegnung } })} – BSApp-Liga</title>
	{:else}
		<title>Match – BSApp-Liga</title>
	{/if}
</svelte:head>

<div class="container py-4" style="max-width:960px">

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if !match}
		<p class="text-muted text-center py-4">{$_('match_detail.not_found')}</p>
	{:else}

		<Breadcrumb
			items={[
				{ label: $_('ligen_uebersicht.title'), href: '/ligen' },
				{ label: match.liga_name, href: `/ligen/${ligaId}` },
				{ label: $_('match_detail.title', { values: { nr: match.nr, beg: match.begegnung } }) }
			]}
		/>

		<!-- Header -->
		<h2 class="mb-1 fw-semibold">
			{$_('match_detail.title', { values: { nr: match.nr, beg: match.begegnung } })}
		</h2>
		<p class="text-muted mb-4 small">
			<Icon name="trophy" class="me-1" />{match.liga_name}
			&nbsp;·&nbsp;
			<Icon name="calendar3" class="me-1" />{match.datum}
			&nbsp;·&nbsp;
			{$_('match_detail.wettkampftag')} {match.wettkampftag_tag}
		</p>

		<!-- Ergebnis-Übersicht -->
		<div class="card shadow-sm border-0 mb-4">
			<div class="card-body">
				<div class="d-flex align-items-center justify-content-center gap-4 flex-wrap py-2">
					<!-- Heim -->
					<div class="text-center" style="min-width: 140px;">
						<div class="fw-semibold">{match.heim.mannschaft_name ?? '–'}</div>
						<div class="text-muted small">{$_('match_detail.section_heim')}</div>
					</div>

					<!-- Sätze + Punkte -->
					<div class="text-center">
						<div class="d-flex align-items-center gap-2 mb-1 justify-content-center">
							{#each [0,1,2,3,4] as i (i)}
								<span class="badge bg-secondary-subtle text-secondary-emphasis" style="min-width:32px;">
									{satzSumme(match.heim, i)}:{satzSumme(match.gast, i)}
								</span>
							{/each}
						</div>
						<div class="d-flex align-items-center gap-3 justify-content-center">
							<span class="fs-4 fw-bold">
								{val(match.heim.satzpunkte)}:{val(match.gast.satzpunkte)}
							</span>
							<span class="badge fs-6 {match.heim.matchpunkte !== null && match.gast.matchpunkte !== null
								? (match.heim.matchpunkte > match.gast.matchpunkte ? 'bg-success' : match.heim.matchpunkte < match.gast.matchpunkte ? 'bg-danger' : 'bg-secondary')
								: 'bg-secondary'}">
								{val(match.heim.matchpunkte)}:{val(match.gast.matchpunkte)} MP
							</span>
						</div>
					</div>

					<!-- Gast -->
					<div class="text-center" style="min-width: 140px;">
						<div class="fw-semibold">{match.gast.mannschaft_name ?? '–'}</div>
						<div class="text-muted small">{$_('match_detail.section_gast')}</div>
					</div>
				</div>
			</div>
		</div>

		<!-- Schützen-Tabellen nebeneinander -->
		<div class="row g-4">

			<!-- Heim -->
			<div class="col-12 col-lg-6">
				<h5 class="fw-semibold mb-3">
					{$_('match_detail.section_heim')}
					{#if match.heim.mannschaft_name}
						<span class="text-muted fw-normal small ms-1">– {match.heim.mannschaft_name}</span>
					{/if}
				</h5>
				{#if match.heim.schuetzen.length === 0}
					<p class="text-muted small">–</p>
				{:else}
					<div class="table-responsive">
						<table class="table table-striped table-hover align-middle small mb-0">
							<thead class="table-light">
								<tr>
									<th class="text-center">{$_('match_detail.col_rueckennummer')}</th>
									<th>{$_('match_detail.col_name')}</th>
									{#each [1,2,3,4,5] as n (n)}
										<th class="text-center" colspan="2">{$_('match_detail.col_satz', { values: { n } })}</th>
									{/each}
									<th class="text-center">{$_('match_detail.col_schnitt')}</th>
								</tr>
								<tr class="table-secondary text-muted" style="font-size:0.7rem;">
									<th></th>
									<th></th>
									{#each [1,2,3,4,5] as _i (_i)}
										<th class="text-center">{$_('match_detail.col_pfeil1')}</th>
										<th class="text-center">{$_('match_detail.col_pfeil2')}</th>
									{/each}
									<th></th>
								</tr>
							</thead>
							<tbody>
								{#each match.heim.schuetzen as s (s.vereinsmitglied_id)}
									<tr>
										<td class="text-center text-muted">{val(s.rueckennummer)}</td>
										<td class="fw-semibold">{s.name}</td>
										{#each s.passen as p, i (i)}
											<td class="text-center">{val(p.pfeil1)}</td>
											<td class="text-center">{val(p.pfeil2)}</td>
										{/each}
										<td class="text-center fw-semibold text-primary">{val(s.schnitt)}</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				{/if}
			</div>

			<!-- Gast -->
			<div class="col-12 col-lg-6">
				<h5 class="fw-semibold mb-3">
					{$_('match_detail.section_gast')}
					{#if match.gast.mannschaft_name}
						<span class="text-muted fw-normal small ms-1">– {match.gast.mannschaft_name}</span>
					{/if}
				</h5>
				{#if match.gast.schuetzen.length === 0}
					<p class="text-muted small">–</p>
				{:else}
					<div class="table-responsive">
						<table class="table table-striped table-hover align-middle small mb-0">
							<thead class="table-light">
								<tr>
									<th class="text-center">{$_('match_detail.col_rueckennummer')}</th>
									<th>{$_('match_detail.col_name')}</th>
									{#each [1,2,3,4,5] as n (n)}
										<th class="text-center" colspan="2">{$_('match_detail.col_satz', { values: { n } })}</th>
									{/each}
									<th class="text-center">{$_('match_detail.col_schnitt')}</th>
								</tr>
								<tr class="table-secondary text-muted" style="font-size:0.7rem;">
									<th></th>
									<th></th>
									{#each [1,2,3,4,5] as _i (_i)}
										<th class="text-center">{$_('match_detail.col_pfeil1')}</th>
										<th class="text-center">{$_('match_detail.col_pfeil2')}</th>
									{/each}
									<th></th>
								</tr>
							</thead>
							<tbody>
								{#each match.gast.schuetzen as s (s.vereinsmitglied_id)}
									<tr>
										<td class="text-center text-muted">{val(s.rueckennummer)}</td>
										<td class="fw-semibold">{s.name}</td>
										{#each s.passen as p, i (i)}
											<td class="text-center">{val(p.pfeil1)}</td>
											<td class="text-center">{val(p.pfeil2)}</td>
										{/each}
										<td class="text-center fw-semibold text-primary">{val(s.schnitt)}</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				{/if}
			</div>

		</div>
	{/if}
</div>
