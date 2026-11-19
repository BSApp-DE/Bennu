<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Icon, Spinner } from '@sveltestrap/sveltestrap';
	import {
		publicApi,
		type PersonalBestContext,
		type PublicShooterPersonalBests
	} from '$lib/api/public';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		memberId: number;
		/** null = alle Saisons (Karrierebestleistungen) */
		eventId: number | null;
	}
	let { memberId, eventId }: Props = $props();

	let data = $state<PublicShooterPersonalBests | null>(null);
	let loading = $state(true);

	$effect(() => {
		const mid = memberId;
		const eid = eventId;
		let cancelled = false;
		loading = true;
		data = null;
		publicApi
			.getShooterPersonalBests(mid, eid)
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

	const fmtDate = (iso: string | null) =>
		iso
			? new Date(iso + 'T00:00:00').toLocaleDateString('de-DE', {
					day: '2-digit',
					month: '2-digit',
					year: 'numeric'
				})
			: '–';
</script>

{#snippet context(c: PersonalBestContext)}
	<p class="mb-1 small">
		{fmtDate(c.date)}{#if eventId === null}
			· {$_('schuetze.best_saison', { values: { season: c.season } })}{/if}
	</p>
	{#if c.opponent_name}
		<p class="mb-1 small">{$_('schuetze.best_gegner', { values: { name: c.opponent_name } })}</p>
	{/if}
	<a class="small" href="/ligen/{c.league_id}/match/{c.match_id}"
		>{$_('schuetze.best_zur_begegnung')}</a
	>
{/snippet}

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if !data || (!data.best_set && !data.best_match)}
	<p class="text-muted mb-0">{$_('schuetze.best_keine')}</p>
{:else}
	<div class="row g-3">
		<div class="col-12 col-md-6">
			<div class="border rounded p-3 h-100">
				<h3 class="h6"><Icon name="bullseye" class="me-1" />{$_('schuetze.best_passe')}</h3>
				{#if data.best_set}
					<p class="fs-3 fw-semibold mb-1 text-success">
						{$_('schuetze.best_passe_ringe', { values: { n: data.best_set.rings } })}
					</p>
					<p class="mb-1 small">
						{$_('schuetze.best_passe_satz', {
							values: { satz: data.best_set.set_number, tag: data.best_set.match_day_number }
						})}
					</p>
					{@render context(data.best_set)}
				{/if}
			</div>
		</div>
		<div class="col-12 col-md-6">
			<div class="border rounded p-3 h-100">
				<h3 class="h6">
					<Icon name="trophy" class="me-1" />{$_('schuetze.best_match')}
					<span
						class="text-muted ms-1"
						role="img"
						aria-label={$_('schuetze.best_match_hinweis')}
						title={$_('schuetze.best_match_hinweis')}><Icon name="info-circle" /></span
					>
				</h3>
				{#if data.best_match}
					<p class="fs-3 fw-semibold mb-1 text-success">
						{$_('schuetze.best_match_schnitt', {
							values: { n: data.best_match.average.toFixed(2) }
						})}
					</p>
					<p class="mb-1 small">
						{$_('schuetze.best_match_details', {
							values: {
								rings: data.best_match.rings,
								arrows: data.best_match.arrow_count,
								passes: data.best_match.pass_count
							}
						})}
					</p>
					{@render context(data.best_match)}
				{:else}
					<p class="text-muted mb-0">{$_('schuetze.best_match_keins')}</p>
				{/if}
			</div>
		</div>
	</div>
	<p class="text-muted small mt-3 mb-0">{$_('schuetze.best_match_hinweis')}</p>
{/if}
