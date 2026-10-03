<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { untrack } from 'svelte';
	import {
		Modal,
		ModalHeader,
		ModalBody,
		ModalFooter,
		Button,
		Badge,
		Icon,
		Input,
		Spinner,
		Table
	} from '@sveltestrap/sveltestrap';
	import { auth } from '$lib/stores/auth.svelte';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { adminApi, type AdminUser, type BenutzerAenderung } from '$lib/api/admin';

	interface Props {
		isOpen?: boolean;
		toggle: () => void;
		/** Wenn gesetzt: Historie ist auf diesen Benutzer vorgefiltert (Suchfeld entfällt). */
		benutzer?: AdminUser;
	}

	let { isOpen = false, toggle, benutzer }: Props = $props();

	const PAGE_SIZE = 50;
	const AKTIONEN = [
		'verein_zugeordnet',
		'verein_entfernt',
		'rolle_hinzugefuegt',
		'rolle_entfernt',
		'staff_geaendert',
		'aktiv_geaendert',
		'benutzer_angelegt',
		'benutzer_geloescht',
		'totp_zurueckgesetzt'
	];

	let items = $state<BenutzerAenderung[]>([]);
	let total = $state(0);
	let loading = $state(false);
	let suche = $state('');
	let aktion = $state('');
	// Verwirft veraltete Antworten bei schnellem Tippen/Wechsel.
	let requestId = 0;
	let debounceTimer: ReturnType<typeof setTimeout> | undefined;
	// Filter-Schlüssel der zuletzt geladenen Liste — verhindert Doppel-Laden beim Zurücksetzen.
	let loadedKey = '';

	function filterKey() {
		return `${benutzer ? '' : suche.trim()}|${aktion}`;
	}

	async function load(append = false) {
		const id = ++requestId;
		loadedKey = filterKey();
		loading = true;
		try {
			const res = await adminApi.getBenutzerHistorie(auth.accessToken!, {
				benutzer_id: benutzer?.id,
				suche: benutzer ? undefined : suche.trim() || undefined,
				aktion: aktion || undefined,
				limit: PAGE_SIZE,
				offset: append ? items.length : 0
			});
			if (id !== requestId) return;
			items = append ? [...items, ...res.items] : res.items;
			total = res.total;
		} catch (e) {
			if (id !== requestId) return;
			toastFromError(e);
		} finally {
			if (id === requestId) loading = false;
		}
	}

	// Beim Öffnen: Zustand komplett zurücksetzen und neu laden. untrack: load() liest die
	// Filter-States — ohne untrack würde jede Filteränderung diesen Effekt neu auslösen und
	// die Filter wieder zurücksetzen.
	$effect(() => {
		if (isOpen) {
			untrack(() => {
				suche = '';
				aktion = '';
				items = [];
				total = 0;
				load();
			});
		} else {
			requestId++;
			clearTimeout(debounceTimer);
		}
	});

	// Filteränderungen (Suche debounced, Aktion ebenso) laden die Liste neu. Bewusst über
	// $effect statt oninput/onchange: bind:value wird erst nach dem Event-Handler gesetzt.
	$effect(() => {
		const key = filterKey();
		if (!isOpen || key === loadedKey) return;
		clearTimeout(debounceTimer);
		debounceTimer = setTimeout(() => load(), 300);
		return () => clearTimeout(debounceTimer);
	});

	function formatZeitpunkt(iso: string): string {
		return new Date(iso).toLocaleString('de-DE', {
			timeZone: 'Europe/Berlin',
			dateStyle: 'short',
			timeStyle: 'short'
		});
	}

	function aktionText(e: BenutzerAenderung): string {
		const label = $_(`admin.historie.aktion.${e.aktion}`);
		if (e.aktion === 'staff_geaendert' || e.aktion === 'aktiv_geaendert') {
			const yesNo = (v: unknown) => $_(v ? 'admin.historie.ja' : 'admin.historie.nein');
			return `${label}: ${yesNo(e.details.alt)} → ${yesNo(e.details.neu)}`;
		}
		return label;
	}
</script>

<Modal {isOpen} {toggle} size="xl" scrollable>
	<ModalHeader {toggle}>
		<Icon name="clock-history" class="me-2" />
		{#if benutzer}
			{$_('admin.historie.title_user', { values: { username: benutzer.username } })}
		{:else}
			{$_('admin.historie.title')}
		{/if}
	</ModalHeader>
	<ModalBody>
		<div class="row g-2 mb-3">
			{#if !benutzer}
				<div class="col-md-6">
					<Input
						id="historie-suche"
						type="search"
						placeholder={$_('admin.historie.suche_placeholder')}
						aria-label={$_('admin.historie.suche_placeholder')}
						bind:value={suche}
					/>
				</div>
			{/if}
			<div class="col-md-6">
				<select
					id="historie-aktion"
					class="form-select"
					aria-label={$_('admin.historie.aktion_filter')}
					value={aktion}
					onchange={(e) => (aktion = e.currentTarget.value)}
				>
					<option value="">{$_('admin.historie.alle_aktionen')}</option>
					{#each AKTIONEN as a (a)}
						<option value={a}>{$_(`admin.historie.aktion.${a}`)}</option>
					{/each}
				</select>
			</div>
		</div>

		{#if loading && items.length === 0}
			<div class="text-center py-4"><Spinner /></div>
		{:else if items.length === 0}
			<p class="text-muted text-center py-4 mb-0">{$_('admin.historie.leer')}</p>
		{:else}
			<div class="table-responsive">
				<Table striped hover size="sm" class="align-middle">
					<thead>
						<tr>
							<th>{$_('admin.historie.col_zeitpunkt')}</th>
							<th>{$_('admin.historie.col_benutzer')}</th>
							<th>{$_('admin.historie.col_akteur')}</th>
							<th>{$_('admin.historie.col_aktion')}</th>
							<th>{$_('admin.historie.col_verein')}</th>
							<th>{$_('admin.historie.col_rolle')}</th>
						</tr>
					</thead>
					<tbody>
						{#each items as e (e.id)}
							<tr>
								<td class="text-nowrap">{formatZeitpunkt(e.zeitpunkt)}</td>
								<td>
									{e.benutzer_name}
									{#if e.benutzer_geloescht}
										<Badge color="secondary" class="ms-1">{$_('admin.historie.geloescht')}</Badge>
									{/if}
								</td>
								<td>{e.akteur_name || '—'}</td>
								<td>{aktionText(e)}</td>
								<td>{e.verein_name || '—'}</td>
								<td>{e.rolle || '—'}</td>
							</tr>
						{/each}
					</tbody>
				</Table>
			</div>
			<div class="d-flex justify-content-between align-items-center">
				<span class="text-muted small">
					{$_('admin.historie.anzahl', { values: { shown: items.length, total } })}
				</span>
				{#if items.length < total}
					<Button color="primary" size="sm" disabled={loading} onclick={() => load(true)}>
						{#if loading}<Spinner size="sm" class="me-1" />{/if}
						{$_('admin.historie.mehr_laden')}
					</Button>
				{/if}
			</div>
		{/if}
	</ModalBody>
	<ModalFooter>
		<Button color="secondary" onclick={toggle}>{$_('admin.historie.schliessen')}</Button>
	</ModalFooter>
</Modal>
