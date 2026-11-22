<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { untrack } from 'svelte';
	import { auth } from '$lib/stores/auth.svelte';
	import { APIError } from '$lib/api/client';
	import { kiApi, type KiEntwurfResponse, type KiLimitData, type KiStatus } from '$lib/api/ki';
	import { publicApi, type PublicVeranstaltung, type PublicWettkampftag } from '$lib/api/public';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
		Modal,
		ModalHeader,
		ModalBody,
		ModalFooter,
		Button,
		Spinner,
		Icon
	} from '@sveltestrap/sveltestrap';

	interface Props {
		open: boolean;
		ligaId: number;
		status: KiStatus;
		onClose: () => void;
		onResult: (result: KiEntwurfResponse) => void;
	}
	let { open, ligaId, status, onClose, onResult }: Props = $props();

	const HINWEISE_MAX = 1000;

	let veranstaltungen = $state<PublicVeranstaltung[]>([]);
	let tage = $state<PublicWettkampftag[]>([]);
	let veranstaltungId = $state('');
	let tagId = $state('');
	let stil = $state('');
	let umfang = $state('');
	let hinweise = $state('');
	let archiv = $state(false);
	let stilbeispiele = $state(false);
	let loading = $state(true);
	let submitting = $state(false);

	const budgetLeer = $derived((status.budget_remaining ?? 0) <= 0);
	const canSubmit = $derived(
		!!(veranstaltungId && stil && umfang) && !loading && !submitting && !budgetLeer
	);

	// Immer Berliner Datum: das Budget-Periodenende (z. B. 01.12. 00:00 MEZ) darf nicht je nach
	// Zeitzone des Browsers auf den Vortag fallen
	function datumKurz(d: string): string {
		return new Date(d).toLocaleDateString('de-DE', {
			timeZone: 'Europe/Berlin',
			day: '2-digit',
			month: '2-digit',
			year: 'numeric'
		});
	}

	function betrag(n: number | null): string {
		if (n === null) return '';
		if (status.budget_unit === 'tokens') {
			return $_('ki.einheit_tokens', { values: { n: n.toLocaleString('de-DE') } });
		}
		return n.toLocaleString('de-DE', {
			style: 'currency',
			currency: 'EUR',
			minimumFractionDigits: 2,
			maximumFractionDigits: 3
		});
	}

	// periode_ende ist der Beginn der nächsten Periode (exklusiv) → letzter Tag = eine Minute davor
	const periodenEnde = $derived(
		status.period_end
			? datumKurz(new Date(Date.parse(status.period_end) - 60_000).toISOString())
			: ''
	);

	async function ladeTage(vaId: string) {
		tage = [];
		tagId = '';
		if (!vaId) return;
		try {
			const liste = await publicApi.listWettkampftage(Number(vaId));
			if (veranstaltungId !== vaId) return; // inzwischen anders gewählt
			tage = liste;
			// Vorbelegung: jüngster bereits stattgefundener Wettkampftag, sonst „Ganze Saison“
			const heute = new Date().toLocaleDateString('sv-SE');
			const vergangene = liste.filter((t) => t.date <= heute);
			tagId = vergangene.length ? String(vergangene[vergangene.length - 1].id) : '';
		} catch (e) {
			toastFromError(e);
		}
	}

	// Beim Öffnen immer den kompletten Zustand zurücksetzen (Komponente bleibt gemountet)
	async function init(forLiga: number) {
		loading = true;
		submitting = false;
		veranstaltungen = [];
		tage = [];
		veranstaltungId = '';
		tagId = '';
		hinweise = '';
		archiv = false;
		stilbeispiele = false;
		stil = status.styles.find((s) => s.key === 'lebendig')?.key ?? status.styles[0]?.key ?? '';
		umfang = status.lengths.find((u) => u.key === 'mittel')?.key ?? status.lengths[0]?.key ?? '';
		try {
			const liste = await publicApi.listVeranstaltungen(forLiga);
			veranstaltungen = liste;
			if (liste.length) {
				veranstaltungId = String(liste[0].id);
				await ladeTage(veranstaltungId);
			}
		} catch (e) {
			toasts.error($_('ki.laden_fehler'));
			void e;
		} finally {
			loading = false;
		}
	}

	let wasOpen = false;
	$effect(() => {
		if (open && !wasOpen) {
			wasOpen = true;
			const forLiga = ligaId;
			untrack(() => void init(forLiga));
		} else if (!open) {
			wasOpen = false;
		}
	});

	async function onVeranstaltungChange(e: Event) {
		veranstaltungId = (e.currentTarget as HTMLSelectElement).value;
		await ladeTage(veranstaltungId);
	}

	function zeigeFehler(e: unknown) {
		if (e instanceof APIError) {
			const data = (e.data ?? {}) as Partial<KiLimitData>;
			if (e.status === 429) {
				if (data.reason === 'budget') {
					toasts.error(
						data.period_end
							? $_('ki.limit_budget', { values: { datum: datumKurz(data.period_end) } })
							: $_('ki.limit_budget_ohne_datum')
					);
				} else {
					toasts.error(data.detail ?? $_('ki.limit_budget_ohne_datum'));
				}
				return;
			}
			if (e.status === 502 || e.status === 504) {
				toasts.error($_('ki.nicht_erreichbar'));
				return;
			}
			if (e.status === 503) {
				toasts.error($_('ki.nicht_eingerichtet'));
				return;
			}
		}
		toastFromError(e);
	}

	async function submit(e: Event) {
		e.preventDefault();
		if (!canSubmit) return;
		submitting = true;
		try {
			const result = await kiApi.createLigaBerichtEntwurf(auth.accessToken!, {
				league_id: ligaId,
				...(tagId ? { match_day_id: Number(tagId) } : { event_id: Number(veranstaltungId) }),
				style: stil,
				length: umfang,
				notes: hinweise.trim() || undefined,
				archive: archiv,
				style_examples: stilbeispiele
			});
			onResult(result);
		} catch (err) {
			zeigeFehler(err); // Modal bleibt offen, Eingaben bleiben erhalten
		} finally {
			submitting = false;
		}
	}
</script>

{#if open}
	<Modal isOpen={true} toggle={submitting ? undefined : onClose} size="lg">
		<ModalHeader toggle={submitting ? undefined : onClose}>
			<Icon name="stars" class="me-2 text-primary" />{$_('ki.modal_title')}
		</ModalHeader>
		<form onsubmit={submit}>
			<ModalBody>
				<p class="text-muted small">{$_('ki.intro')}</p>

				{#if loading}
					<div class="text-center py-4"><Spinner /></div>
				{:else if veranstaltungen.length === 0}
					<p class="text-muted mb-0" id="ki-keine-daten">{$_('ki.keine_daten')}</p>
				{:else}
					<div class="row g-3 mb-3">
						<div class="col-md-6">
							<label class="form-label" for="ki-veranstaltung">{$_('ki.veranstaltung')}</label>
							<select
								id="ki-veranstaltung"
								class="form-select"
								value={veranstaltungId}
								onchange={onVeranstaltungChange}
							>
								{#each veranstaltungen as v (v.id)}
									<option value={String(v.id)}
										>{$_('ki.saison_option', { values: { jahr: v.sport_year } })}</option
									>
								{/each}
							</select>
						</div>
						<div class="col-md-6">
							<label class="form-label" for="ki-tag">{$_('ki.wettkampftag')}</label>
							<select
								id="ki-tag"
								class="form-select"
								value={tagId}
								onchange={(e) => (tagId = e.currentTarget.value)}
							>
								<option value="">{$_('ki.ganze_saison')}</option>
								{#each tage as t (t.id)}
									<option value={String(t.id)}
										>{$_('ki.tag_option', {
											values: { tag: t.day_number, datum: datumKurz(t.date) }
										})}</option
									>
								{/each}
							</select>
						</div>
						<div class="col-md-6">
							<label class="form-label" for="ki-stil">{$_('ki.stil')}</label>
							<select
								id="ki-stil"
								class="form-select"
								value={stil}
								onchange={(e) => (stil = e.currentTarget.value)}
							>
								{#each status.styles as s (s.key)}
									<option value={s.key}>{s.label}</option>
								{/each}
							</select>
						</div>
						<div class="col-md-6">
							<label class="form-label" for="ki-umfang">{$_('ki.umfang')}</label>
							<select
								id="ki-umfang"
								class="form-select"
								value={umfang}
								onchange={(e) => (umfang = e.currentTarget.value)}
							>
								{#each status.lengths as u (u.key)}
									<option value={u.key}>{u.label}</option>
								{/each}
							</select>
						</div>
					</div>

					<div class="mb-3">
						<label class="form-label" for="ki-hinweise">{$_('ki.hinweise')}</label>
						<textarea
							id="ki-hinweise"
							class="form-control"
							rows="3"
							maxlength={HINWEISE_MAX}
							placeholder={$_('ki.hinweise_placeholder')}
							bind:value={hinweise}
						></textarea>
						<div class="form-text d-flex justify-content-between gap-3">
							<span>{$_('ki.hinweise_hint')}</span>
							<span id="ki-hinweise-zaehler" class="text-nowrap"
								>{hinweise.length} / {HINWEISE_MAX}</span
							>
						</div>
					</div>

					<div class="form-check mb-2">
						<input id="ki-archiv" class="form-check-input" type="checkbox" bind:checked={archiv} />
						<label class="form-check-label" for="ki-archiv">{$_('ki.archiv')}</label>
					</div>
					<div class="form-check mb-3">
						<input
							id="ki-stilbeispiele"
							class="form-check-input"
							type="checkbox"
							bind:checked={stilbeispiele}
						/>
						<label class="form-check-label" for="ki-stilbeispiele">{$_('ki.stilbeispiele')}</label>
					</div>
				{/if}

				{#if status.budget_remaining !== null}
					<div
						id="ki-budget"
						class="small {budgetLeer ? 'text-danger fw-semibold' : 'text-muted'} mt-2"
					>
						<Icon name="wallet2" class="me-1" />
						{#if budgetLeer}
							{$_('ki.budget_leer')}
						{:else}
							{$_('ki.budget', {
								values: {
									rest: betrag(status.budget_remaining),
									gesamt: betrag(status.budget_total),
									datum: periodenEnde
								}
							})}
						{/if}
					</div>
				{/if}
			</ModalBody>
			<ModalFooter>
				<Button color="secondary" type="button" disabled={submitting} onclick={onClose}>
					<Icon name="x-lg" class="me-1" />{$_('ki.abbrechen')}
				</Button>
				<Button color="success" type="submit" disabled={!canSubmit}>
					{#if submitting}
						<Spinner size="sm" class="me-1" />{$_('ki.erstellt_gerade')}
					{:else}
						<Icon name="stars" class="me-1" />{$_('ki.erstellen')}
					{/if}
				</Button>
			</ModalFooter>
		</form>
	</Modal>
{/if}
