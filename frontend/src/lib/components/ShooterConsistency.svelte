<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Alert, Badge, Spinner } from '@sveltestrap/sveltestrap';
	import { publicApi, type PublicShooterConsistency } from '$lib/api/public';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		memberId: number;
		/** null = alle Saisons */
		eventId: number | null;
	}
	let { memberId, eventId }: Props = $props();

	let data = $state<PublicShooterConsistency | null>(null);
	let loading = $state(true);

	$effect(() => {
		const mid = memberId;
		const eid = eventId;
		let cancelled = false;
		loading = true;
		data = null;
		publicApi
			.getShooterConsistency(mid, eid)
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

	const RATING: Record<string, { color: string; key: string }> = {
		very_consistent: { color: 'success', key: 'schuetze.konstanz_sehr_konstant' },
		consistent: { color: 'primary', key: 'schuetze.konstanz_konstant' },
		fluctuating: { color: 'warning', key: 'schuetze.konstanz_schwankend' }
	};

	const fmt = (v: number | null | undefined, digits = 2) =>
		v === null || v === undefined ? '–' : v.toFixed(digits);
</script>

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if !data || data.pass_count === 0 || !data.set}
	<p class="text-muted mb-0">{$_('schuetze.treffer_keine')}</p>
{:else}
	{#if !data.enough_data}
		<Alert color="info" class="mb-3">{$_('schuetze.konstanz_zu_wenig')}</Alert>
	{/if}
	<div class="table-responsive">
		<table class="table table-sm table-striped table-hover mb-2">
			<tbody>
				<tr>
					<th scope="row" class="fw-normal">{$_('schuetze.konstanz_passe_schnitt')}</th>
					<td class="text-end">{fmt(data.set.average)}</td>
				</tr>
				<tr>
					<th scope="row" class="fw-normal">{$_('schuetze.konstanz_passe_std')}</th>
					<td class="text-end">{fmt(data.set.std_dev)}</td>
				</tr>
				<tr>
					<th scope="row" class="fw-normal">{$_('schuetze.konstanz_min')}</th>
					<td class="text-end">{fmt(data.set.min, 0)}</td>
				</tr>
				<tr>
					<th scope="row" class="fw-normal">{$_('schuetze.konstanz_max')}</th>
					<td class="text-end">{fmt(data.set.max, 0)}</td>
				</tr>
				<tr>
					<th scope="row" class="fw-normal">{$_('schuetze.konstanz_median')}</th>
					<td class="text-end">{fmt(data.set.median, 1)}</td>
				</tr>
				{#if data.arrow}
					<tr>
						<th scope="row" class="fw-normal">{$_('schuetze.konstanz_pfeil_schnitt')}</th>
						<td class="text-end">{fmt(data.arrow.average)}</td>
					</tr>
					<tr>
						<th scope="row" class="fw-normal">{$_('schuetze.konstanz_pfeil_std')}</th>
						<td class="text-end">{fmt(data.arrow.std_dev)}</td>
					</tr>
				{/if}
				<tr>
					<th scope="row" class="fw-normal">{$_('schuetze.konstanz_cv')}</th>
					<td class="text-end">
						{data.variation_coefficient === null ? '–' : `${fmt(data.variation_coefficient, 1)} %`}
					</td>
				</tr>
				{#if data.rating}
					<tr>
						<th scope="row" class="fw-normal">{$_('schuetze.konstanz_einstufung')}</th>
						<td class="text-end">
							<Badge color={RATING[data.rating].color}>{$_(RATING[data.rating].key)}</Badge>
						</td>
					</tr>
				{/if}
			</tbody>
		</table>
	</div>
	<p class="text-muted small mb-1">
		{$_('schuetze.konstanz_passen', { values: { n: data.pass_count } })}
	</p>
	<p class="text-muted small mb-0">{$_('schuetze.konstanz_erklaerung')}</p>
{/if}
