<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Badge, Spinner } from '@sveltestrap/sveltestrap';
	import { publicApi, type PublicTeamRecord } from '$lib/api/public';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		teamId: number;
	}
	let { teamId }: Props = $props();

	let data = $state<PublicTeamRecord | null>(null);
	let loading = $state(true);

	$effect(() => {
		const id = teamId;
		let cancelled = false;
		loading = true;
		data = null;
		publicApi
			.getTeamRecord(id)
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

	const totalSets = $derived(data ? data.sets_won + data.sets_drawn + data.sets_lost : 0);
	const pct = (n: number) => (totalSets ? (n / totalSets) * 100 : 0);
	const hasData = $derived(!!data && (data.encounters > 0 || totalSets > 0));
</script>

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if !data || !hasData}
	<p class="text-muted mb-0">{$_('mannschaft.bilanz_keine')}</p>
{:else}
	<div class="row g-3">
		<div class="col-12 col-md-4">
			<div class="border rounded p-3 h-100">
				<h3 class="h6">{$_('mannschaft.bilanz_matches')}</h3>
				<div class="d-flex flex-wrap gap-2 mb-2">
					<Badge color="success" class="fs-6">
						{$_('mannschaft.bilanz_siege')}: {data.wins}
					</Badge>
					<Badge color="secondary" class="fs-6">
						{$_('mannschaft.bilanz_unentschieden')}: {data.draws}
					</Badge>
					<Badge color="danger" class="fs-6">
						{$_('mannschaft.bilanz_niederlagen')}: {data.losses}
					</Badge>
				</div>
				<p class="text-muted small mb-0">
					{$_('mannschaft.bilanz_begegnungen', { values: { n: data.encounters } })}
				</p>
			</div>
		</div>
		<div class="col-12 col-md-4">
			<div class="border rounded p-3 h-100">
				<h3 class="h6">{$_('mannschaft.bilanz_saetze')}</h3>
				<ul class="list-unstyled mb-2">
					<li>{$_('mannschaft.bilanz_saetze_gewonnen')}: <strong>{data.sets_won}</strong></li>
					<li>
						{$_('mannschaft.bilanz_saetze_unentschieden')}: <strong>{data.sets_drawn}</strong>
					</li>
					<li>{$_('mannschaft.bilanz_saetze_verloren')}: <strong>{data.sets_lost}</strong></li>
				</ul>
				{#if data.set_win_share !== null}
					<p class="text-muted small mb-0">
						{$_('mannschaft.bilanz_anteil', { values: { n: data.set_win_share.toFixed(1) } })}
					</p>
				{/if}
			</div>
		</div>
		<div class="col-12 col-md-4">
			<div class="border rounded p-3 h-100">
				<h3 class="h6">{$_('mannschaft.bilanz_satzpunkte')}</h3>
				<p class="fs-4 fw-semibold mb-1">
					{$_('mannschaft.bilanz_satzpunkte_wert', {
						values: { for: data.set_points_for, against: data.set_points_against }
					})}
				</p>
				{#if data.set_point_quota !== null}
					<p class="text-muted small mb-0">
						{$_('mannschaft.bilanz_quote', { values: { n: data.set_point_quota.toFixed(1) } })}
					</p>
				{/if}
			</div>
		</div>
	</div>
	{#if totalSets > 0}
		<div
			class="progress mt-3"
			role="img"
			aria-label={$_('mannschaft.bilanz_chart_label', {
				values: { won: data.sets_won, drawn: data.sets_drawn, lost: data.sets_lost }
			})}
		>
			<div class="progress-bar bg-success" style="width: {pct(data.sets_won)}%"></div>
			<div class="progress-bar bg-secondary" style="width: {pct(data.sets_drawn)}%"></div>
			<div class="progress-bar bg-danger" style="width: {pct(data.sets_lost)}%"></div>
		</div>
	{/if}
	<p class="text-muted small mt-2 mb-0">{$_('mannschaft.bilanz_hinweis')}</p>
{/if}
