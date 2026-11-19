<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Badge, Spinner } from '@sveltestrap/sveltestrap';
	import { publicApi, type CloseResultsCount, type PublicTeamCloseResults } from '$lib/api/public';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		teamId: number;
	}
	let { teamId }: Props = $props();

	const SET_RINGS = [1, 2, 3, 5];
	const MATCH_SET_POINTS = [2, 4];

	let setRings = $state(2);
	let matchSetPoints = $state(2);
	let data = $state<PublicTeamCloseResults | null>(null);
	let loading = $state(true);

	$effect(() => {
		const id = teamId;
		const rings = setRings;
		const points = matchSetPoints;
		let cancelled = false;
		loading = true;
		data = null;
		publicApi
			.getTeamCloseResults(id, rings, points)
			.then((d) => {
				if (!cancelled) data = d;
			})
			.catch((e) => {
				// 404 = Veranstaltung noch nicht laufend → einfach kein Inhalt
				if (!cancelled && (e as { status?: number })?.status !== 404) toastFromError(e);
			})
			.finally(() => {
				if (!cancelled) loading = false;
			});
		return () => {
			cancelled = true;
		};
	});
</script>

{#snippet card(title: string, c: CloseResultsCount)}
	<div class="border rounded p-3 h-100">
		<h3 class="h6">{title}</h3>
		<div class="d-flex flex-wrap gap-2 mb-2">
			<Badge color="success" class="fs-6">{$_('mannschaft.knapp_gewonnen')}: {c.won}</Badge>
			<Badge color="secondary" class="fs-6">{$_('mannschaft.knapp_unentschieden')}: {c.drawn}</Badge
			>
			<Badge color="danger" class="fs-6">{$_('mannschaft.knapp_verloren')}: {c.lost}</Badge>
		</div>
		<p class="text-muted small mb-0">
			{$_('mannschaft.knapp_gesamt', { values: { n: c.total } })}
			{#if c.win_rate !== null}
				· {$_('mannschaft.knapp_quote', { values: { n: c.win_rate.toFixed(1) } })}
			{/if}
		</p>
	</div>
{/snippet}

<div class="d-flex flex-wrap gap-3 mb-3">
	<div class="d-flex align-items-center gap-2">
		<label for="close-set-rings" class="form-label mb-0">{$_('mannschaft.knapp_satz_label')}</label>
		<select
			id="close-set-rings"
			class="form-select form-select-sm w-auto"
			value={String(setRings)}
			onchange={(e) => (setRings = Number(e.currentTarget.value))}
		>
			{#each SET_RINGS as n (n)}
				<option value={String(n)}>{n}</option>
			{/each}
		</select>
	</div>
	<div class="d-flex align-items-center gap-2">
		<label for="close-match-points" class="form-label mb-0"
			>{$_('mannschaft.knapp_match_label')}</label
		>
		<select
			id="close-match-points"
			class="form-select form-select-sm w-auto"
			value={String(matchSetPoints)}
			onchange={(e) => (matchSetPoints = Number(e.currentTarget.value))}
		>
			{#each MATCH_SET_POINTS as n (n)}
				<option value={String(n)}>{n}</option>
			{/each}
		</select>
	</div>
</div>

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if !data || (data.sets.total === 0 && data.matches.total === 0)}
	<p class="text-muted mb-0">{$_('mannschaft.knapp_keine')}</p>
{:else}
	<div class="row g-3">
		<div class="col-12 col-md-6">{@render card($_('mannschaft.knapp_saetze'), data.sets)}</div>
		<div class="col-12 col-md-6">{@render card($_('mannschaft.knapp_matches'), data.matches)}</div>
	</div>
	<p class="text-muted small mt-3 mb-1">{$_('mannschaft.knapp_erklaerung_satz')}</p>
	<p class="text-muted small mb-0">{$_('mannschaft.knapp_erklaerung_match')}</p>
{/if}
