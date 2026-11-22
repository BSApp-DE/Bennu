<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Alert, Badge, Spinner } from '@sveltestrap/sveltestrap';
	import {
		publicApi,
		type PublicTeamResultProfile,
		type TeamProfileSetResult
	} from '$lib/api/public';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		teamId: number;
		leagueId: number;
	}
	let { teamId, leagueId }: Props = $props();

	let data = $state<PublicTeamResultProfile | null>(null);
	let loading = $state(true);

	$effect(() => {
		const id = teamId;
		let cancelled = false;
		loading = true;
		data = null;
		publicApi
			.getTeamResultProfile(id)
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

	const RATING: Record<string, { color: string; key: string }> = {
		very_consistent: { color: 'success', key: 'mannschaft.profil_sehr_konstant' },
		consistent: { color: 'primary', key: 'mannschaft.profil_konstant' },
		fluctuating: { color: 'warning', key: 'mannschaft.profil_schwankend' }
	};

	const fmt = (v: number | null, digits = 2) => (v === null ? '–' : v.toFixed(digits));
	const fmtDate = (iso: string | null) =>
		iso
			? new Date(iso + 'T00:00:00').toLocaleDateString('de-DE', {
					day: '2-digit',
					month: '2-digit',
					year: 'numeric'
				})
			: '–';
</script>

{#snippet setCard(title: string, r: TeamProfileSetResult, color: string)}
	<div class="border rounded p-3 h-100">
		<h3 class="h6">{title}</h3>
		<p class="fs-3 fw-semibold mb-1 text-{color}">
			{$_('mannschaft.profil_ringe', { values: { n: r.rings } })}
		</p>
		<p class="mb-1 small">
			{$_('mannschaft.profil_satz_details', {
				values: { satz: r.set_number, tag: r.match_day_number }
			})}
			· {fmtDate(r.date)}
		</p>
		{#if r.opponent_name}
			<p class="mb-1 small">
				{$_('mannschaft.profil_gegner', { values: { name: r.opponent_name } })}
			</p>
		{/if}
		<a class="small" href="/ligen/{leagueId}/match/{r.match_id}"
			>{$_('mannschaft.profil_zur_begegnung')}</a
		>
	</div>
{/snippet}

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if !data || data.set_count === 0}
	<p class="text-muted mb-0">{$_('mannschaft.bilanz_keine')}</p>
{:else}
	{#if !data.enough_data}
		<Alert color="info" class="mb-3">{$_('mannschaft.profil_zu_wenig')}</Alert>
	{/if}
	<div class="row g-3">
		<div class="col-12 col-md-6">
			<div class="border rounded p-3 h-100">
				<table class="table table-sm mb-2">
					<tbody>
						<tr>
							<th scope="row" class="fw-normal">{$_('mannschaft.profil_schnitt')}</th>
							<td class="text-end">{fmt(data.average)}</td>
						</tr>
						<tr>
							<th scope="row" class="fw-normal">{$_('mannschaft.profil_std')}</th>
							<td class="text-end">{fmt(data.std_dev)}</td>
						</tr>
						<tr>
							<th scope="row" class="fw-normal">{$_('mannschaft.profil_cv')}</th>
							<td class="text-end">
								{data.variation_coefficient === null
									? '–'
									: `${fmt(data.variation_coefficient, 1)} %`}
							</td>
						</tr>
						{#if data.rating}
							<tr>
								<th scope="row" class="fw-normal">{$_('mannschaft.profil_einstufung')}</th>
								<td class="text-end">
									<Badge color={RATING[data.rating].color}>{$_(RATING[data.rating].key)}</Badge>
								</td>
							</tr>
						{/if}
					</tbody>
				</table>
				<p class="text-muted small mb-0">
					{$_('mannschaft.profil_saetze', { values: { n: data.set_count } })}
				</p>
			</div>
		</div>
		<div class="col-12 col-sm-6 col-md-3">
			{#if data.best}{@render setCard($_('mannschaft.profil_bestes'), data.best, 'success')}{/if}
		</div>
		<div class="col-12 col-sm-6 col-md-3">
			{#if data.worst}{@render setCard(
					$_('mannschaft.profil_schlechtestes'),
					data.worst,
					'danger'
				)}{/if}
		</div>
	</div>
	<p class="text-muted small mt-3 mb-0">{$_('mannschaft.profil_erklaerung')}</p>
{/if}
