<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { homepageApi, type NaechsterTerminTag } from '$lib/api/homepage';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Spinner, Icon } from '@sveltestrap/sveltestrap';

	interface Props {
		/** Anzahl der Termintage (Datums-Gruppen), nicht der Einzeltermine (Issue #167) */
		count?: number;
	}
	let { count = 5 }: Props = $props();

	/** So viele Termine je Tag sind sofort sichtbar, der Rest hinter „weitere anzeigen“ */
	const VORSCHAU_TERMINE = 2;

	let gruppen = $state<NaechsterTerminTag[]>([]);
	let loading = $state(true);
	let alleAnzeigen = $state<Record<string, boolean>>({});

	onMount(async () => {
		try {
			gruppen = await homepageApi.getNaechsteTermine(count);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});

	function toggle(datum: string) {
		alleAnzeigen = { ...alleAnzeigen, [datum]: !alleAnzeigen[datum] };
	}

	function datumObjekt(d: string): Date {
		return new Date(`${d}T00:00:00`); // lokales Datum, keine UTC-Verschiebung
	}

	function formatDatum(d: string): string {
		return datumObjekt(d).toLocaleDateString('de-DE', {
			weekday: 'short',
			day: '2-digit',
			month: '2-digit',
			year: 'numeric'
		});
	}
</script>

{#if loading}
	<div class="text-center py-4"><Spinner /></div>
{:else if gruppen.length === 0}
	<p class="text-muted text-center py-3 mb-0">
		<Icon name="calendar-x" class="me-1" />{$_('homepage.wettkampftage_leer')}
	</p>
{:else}
	<!-- Eine Tabelle für alle Termintage: der Kopf steht nur einmal, die Datumsspalte ist je Tag
	     über die Zeilen des Tages verbunden (rowspan). -->
	<div class="table-responsive">
		<table class="table table-hover align-middle mb-0" style="min-width: 640px;">
			<thead class="table-light">
				<tr>
					<th>{$_('homepage.col_datum')}</th>
					<th>{$_('homepage.col_liga')}</th>
					<th>{$_('homepage.col_ort')}</th>
					<th>{$_('homepage.col_beginn')}</th>
					<th>{$_('homepage.col_ausrichter')}</th>
				</tr>
			</thead>
			{#each gruppen as g (g.datum)}
				{@const alle = !!alleAnzeigen[g.datum]}
				{@const sichtbar = alle ? g.termine : g.termine.slice(0, VORSCHAU_TERMINE)}
				{@const weitere = g.termine.length - VORSCHAU_TERMINE}
				<tbody id="termine-{g.datum}">
					{#each sichtbar as t, i (t.id)}
						<tr>
							{#if i === 0}
								<th
									scope="rowgroup"
									rowspan={sichtbar.length + (weitere > 0 ? 1 : 0)}
									class="termine-datum text-nowrap align-top"
								>
									<span class="h6 mb-0 fw-semibold">{formatDatum(g.datum)}</span>
								</th>
							{/if}
							<td>
								<a href="/ligen/{t.liga_id}" class="text-decoration-none fw-semibold"
									>{t.liga_name}</a
								>
								<div class="text-muted small">{t.veranstaltung_name} · Tag {t.tag}</div>
							</td>
							<td>
								{t.ortsname || '—'}
								{#if t.ortsinfo}<div class="text-muted small">{t.ortsinfo}</div>{/if}
							</td>
							<td class="text-nowrap">{t.beginn || '—'}</td>
							<td class="text-muted small">{t.ausrichter_name || '—'}</td>
						</tr>
					{/each}
					{#if weitere > 0}
						<tr>
							<td colspan="4" class="p-0">
								<button
									type="button"
									class="termine-mehr btn btn-link text-decoration-none w-100 text-start px-3 py-2"
									aria-expanded={alle}
									aria-controls="termine-{g.datum}"
									onclick={() => toggle(g.datum)}
								>
									<Icon name={alle ? 'chevron-up' : 'chevron-down'} class="me-1" />{alle
										? $_('homepage.termine_weniger')
										: $_('homepage.termine_mehr', { values: { n: weitere } })}
								</button>
							</td>
						</tr>
					{/if}
				</tbody>
			{/each}
		</table>
	</div>
{/if}

<style>
	.termine-datum {
		min-width: 9.5rem;
	}
	.termine-mehr:focus-visible {
		outline: 2px solid var(--bs-primary);
		outline-offset: -2px;
	}
</style>
