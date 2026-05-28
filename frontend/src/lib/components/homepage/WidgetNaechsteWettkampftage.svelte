<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { homepageApi, type NaechsterWettkampftag } from '$lib/api/homepage';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Spinner, Icon } from '@sveltestrap/sveltestrap';

	interface Props {
		count?: number;
	}
	let { count = 5 }: Props = $props();

	let tage = $state<NaechsterWettkampftag[]>([]);
	let loading = $state(true);

	onMount(async () => {
		try {
			tage = await homepageApi.getNaechsteWettkampftage(count);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});

	function formatDatum(d: string): string {
		return new Date(d).toLocaleDateString('de-DE', {
			weekday: 'short',
			day: '2-digit',
			month: '2-digit',
			year: 'numeric'
		});
	}
</script>

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if tage.length === 0}
	<p class="text-muted text-center py-3 mb-0">
		<Icon name="calendar-x" class="me-1" />{$_('homepage.wettkampftage_leer')}
	</p>
{:else}
	<div class="table-responsive">
		<table class="table table-striped table-hover align-middle mb-0">
			<thead class="table-dark">
				<tr>
					<th>{$_('homepage.col_datum')}</th>
					<th>{$_('homepage.col_liga')}</th>
					<th class="d-none d-md-table-cell">{$_('homepage.col_ort')}</th>
					<th class="d-none d-sm-table-cell">{$_('homepage.col_beginn')}</th>
					<th class="d-none d-lg-table-cell">{$_('homepage.col_ausrichter')}</th>
				</tr>
			</thead>
			<tbody>
				{#each tage as t (t.id)}
					<tr>
						<td class="text-nowrap fw-semibold">{formatDatum(t.datum)}</td>
						<td>
							<a href="/ligen/{t.liga_id}" class="text-decoration-none fw-semibold">{t.liga_name}</a>
							<div class="text-muted small">{t.veranstaltung_name} · Tag {t.tag}</div>
						</td>
						<td class="d-none d-md-table-cell">
							{t.ortsname || '—'}
							{#if t.ortsinfo}<div class="text-muted small">{t.ortsinfo}</div>{/if}
						</td>
						<td class="d-none d-sm-table-cell">{t.beginn || '—'}</td>
						<td class="d-none d-lg-table-cell text-muted small">{t.ausrichter_name || '—'}</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{/if}
