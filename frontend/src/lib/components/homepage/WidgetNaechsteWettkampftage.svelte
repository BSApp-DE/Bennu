<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { homepageApi, type NaechsterTerminTag } from '$lib/api/homepage';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Spinner, Icon, Badge } from '@sveltestrap/sveltestrap';

	interface Props {
		/** Anzahl der Termintage (Datums-Gruppen), nicht der Einzeltermine (Issue #167) */
		count?: number;
	}
	let { count = 5 }: Props = $props();

	const MAX_LIGEN_BADGES = 3;

	let gruppen = $state<NaechsterTerminTag[]>([]);
	let loading = $state(true);
	let offen = $state<Record<string, boolean>>({});

	onMount(async () => {
		try {
			gruppen = await homepageApi.getNaechsteTermine(count);
			// Der nächste Termintag ist beim Laden aufgeklappt, die übrigen sind zu
			if (gruppen.length > 0) offen = { [gruppen[0].datum]: true };
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});

	function toggle(datum: string) {
		offen = { ...offen, [datum]: !offen[datum] };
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
	<ul class="list-group list-group-flush termine-gruppen">
		{#each gruppen as g (g.datum)}
			{@const istOffen = !!offen[g.datum]}
			{@const datumText = formatDatum(g.datum)}
			<li class="list-group-item p-0">
				<button
					type="button"
					class="termin-kopf btn btn-link text-decoration-none text-body w-100 text-start d-flex flex-wrap align-items-center gap-2 px-3 py-3"
					aria-expanded={istOffen}
					aria-controls="termine-{g.datum}"
					title={$_(istOffen ? 'homepage.termine_zuklappen' : 'homepage.termine_aufklappen', {
						values: { datum: datumText }
					})}
					onclick={() => toggle(g.datum)}
				>
					<Icon name={istOffen ? 'chevron-down' : 'chevron-right'} class="text-muted" />
					<span class="h6 mb-0 fw-semibold text-nowrap">{datumText}</span>
					<Badge color="primary" class="termine-anzahl termin-badge"
						>{$_('homepage.termine_anzahl', { values: { n: g.anzahl } })}</Badge
					>
					<span
						class="d-flex flex-wrap gap-1 termine-ligen"
						aria-label={$_('homepage.termine_datum_ligen')}
					>
						{#each g.ligen.slice(0, MAX_LIGEN_BADGES) as liga (liga.id)}
							<Badge color="light" class="text-dark border fw-normal termin-badge"
								>{liga.name}</Badge
							>
						{/each}
						{#if g.ligen.length > MAX_LIGEN_BADGES}
							<Badge
								color="secondary"
								class="termine-ligen-mehr termin-badge"
								title={g.ligen
									.slice(MAX_LIGEN_BADGES)
									.map((l) => l.name)
									.join(', ')}>+{g.ligen.length - MAX_LIGEN_BADGES}</Badge
							>
						{/if}
					</span>
				</button>
				{#if istOffen}
					<div id="termine-{g.datum}" class="table-responsive border-top">
						<table
							class="table table-striped table-hover align-middle mb-0"
							style="min-width: 560px;"
						>
							<thead class="table-light">
								<tr>
									<th>{$_('homepage.col_liga')}</th>
									<th>{$_('homepage.col_ort')}</th>
									<th>{$_('homepage.col_beginn')}</th>
									<th>{$_('homepage.col_ausrichter')}</th>
								</tr>
							</thead>
							<tbody>
								{#each g.termine as t (t.id)}
									<tr>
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
							</tbody>
						</table>
					</div>
				{/if}
			</li>
		{/each}
	</ul>
{/if}

<style>
	/* eine Stufe größer als die Badge-Standardgröße (0,75em) */
	:global(.termin-badge) {
		font-size: 0.875rem;
	}
	.termin-kopf:hover {
		background-color: var(--bs-tertiary-bg);
	}
	.termin-kopf:focus-visible {
		outline: 2px solid var(--bs-primary);
		outline-offset: -2px;
	}
</style>
