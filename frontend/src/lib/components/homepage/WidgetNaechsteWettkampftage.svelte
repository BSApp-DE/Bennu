<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { homepageApi, type NaechsterTerminTag } from '$lib/api/homepage';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Spinner, Icon, Button } from '@sveltestrap/sveltestrap';

	interface Props {
		/** Anzahl der Termintage (Datums-Gruppen), nicht der Einzeltermine (Issue #167) */
		count?: number;
	}
	let { count = 5 }: Props = $props();

	/** So viele Termine je Tag sind sofort sichtbar, der Rest hinter „weitere anzeigen“ */
	const VORSCHAU_TERMINE = 2;
	/** Obergrenze der Termintage, die das Backend ausliefert (`tage`, Issue #166) */
	const MAX_TAGE = 50;

	let gruppen = $state<NaechsterTerminTag[]>([]);
	let loading = $state(true);
	let angefragt = $state(0); // so viele Termintage wurden zuletzt angefordert (wird in onMount gesetzt)
	let ladeMehr = $state(false);
	let alleAnzeigen = $state<Record<string, boolean>>({});

	onMount(async () => {
		angefragt = count;
		try {
			gruppen = await homepageApi.getNaechsteTermine(count);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});

	// Gibt es so viele Gruppen wie angefordert, existieren evtl. noch spätere Termintage
	const koennteMehrGeben = $derived(gruppen.length >= angefragt && angefragt < MAX_TAGE);
	const naechsteAnzahl = $derived(Math.min(Math.max(count, 1), MAX_TAGE - angefragt));

	async function mehrLaden() {
		if (ladeMehr) return;
		ladeMehr = true;
		const neu = Math.min(angefragt + Math.max(count, 1), MAX_TAGE);
		try {
			gruppen = await homepageApi.getNaechsteTermine(neu); // aufgeklappte Tage bleiben (nach Datum)
			angefragt = neu;
		} catch (e) {
			toastFromError(e);
		} finally {
			ladeMehr = false;
		}
	}

	// Ansicht je Termintag; `offset` zählt die sichtbaren Termine davor, damit die Zeilenfarben
	// über alle Termintage hinweg abwechseln (weiß/grau)
	const ansicht = $derived.by(() => {
		let offset = 0;
		return gruppen.map((g) => {
			const alle = !!alleAnzeigen[g.date];
			const sichtbar = alle ? g.appointments : g.appointments.slice(0, VORSCHAU_TERMINE);
			const eintrag = {
				g,
				alle,
				sichtbar,
				weitere: g.appointments.length - VORSCHAU_TERMINE,
				offset
			};
			offset += sichtbar.length;
			return eintrag;
		});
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
			{#each ansicht as { g, alle, sichtbar, weitere, offset } (g.date)}
				<tbody id="termine-{g.date}">
					{#each sichtbar as t, i (t.id)}
						<tr class:termin-grau={(offset + i) % 2 === 1}>
							{#if i === 0}
								<th
									scope="rowgroup"
									rowspan={sichtbar.length + (weitere > 0 ? 1 : 0)}
									class="termine-datum text-nowrap align-top"
								>
									<span class="h6 mb-0 fw-semibold">{formatDatum(g.date)}</span>
								</th>
							{/if}
							<td>
								<a href="/ligen/{t.league_id}" class="text-decoration-none fw-semibold"
									>{t.league_name}</a
								>
								{#if t.association_name}
									<span class="badge text-bg-secondary fw-normal ms-1 align-text-bottom"
										>{t.association_name}</span
									>
								{/if}
								<div class="text-muted small">{t.event_name} · Tag {t.day_number}</div>
							</td>
							<td>
								{t.location_name || '—'}
								{#if t.location_info}<div class="text-muted small">{t.location_info}</div>{/if}
							</td>
							<td class="text-nowrap">{t.start_time || '—'}</td>
							<td class="text-muted small">{t.host_name || '—'}</td>
						</tr>
					{/each}
					{#if weitere > 0}
						<tr>
							<td colspan="4" class="p-0">
								<button
									type="button"
									class="termine-mehr btn btn-link text-decoration-none w-100 text-start px-3 py-2"
									aria-expanded={alle}
									aria-controls="termine-{g.date}"
									onclick={() => toggle(g.date)}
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
	{#if koennteMehrGeben}
		<div class="text-center border-top p-2">
			<Button
				id="termine-mehr-tage"
				color="outline-primary"
				size="sm"
				disabled={ladeMehr}
				onclick={mehrLaden}
			>
				{#if ladeMehr}
					<Spinner size="sm" class="me-1" />
				{:else}
					<Icon name="calendar-plus" class="me-1" />
				{/if}
				{$_('homepage.termine_naechste_tage', { values: { n: naechsteAnzahl } })}
			</Button>
		</div>
	{/if}
{/if}

<style>
	.termine-datum {
		min-width: 9.5rem;
		/* die verbundene Datumszelle bleibt neutral, nur die Terminzeilen wechseln die Farbe */
		--bs-table-bg-type: transparent;
	}
	/* jede zweite Terminzeile grau — dieselbe Farbe wie table-striped (auch im Dunkelmodus) */
	.termin-grau {
		--bs-table-bg-type: var(--bs-table-striped-bg);
	}
	.termine-mehr:focus-visible {
		outline: 2px solid var(--bs-primary);
		outline-offset: -2px;
	}
</style>
