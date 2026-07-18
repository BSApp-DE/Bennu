<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onDestroy, untrack } from 'svelte';
	import { auth } from '$lib/stores/auth.svelte';
	import { druckvorlagenApi, type DruckVorlage, type DokumentTyp } from '$lib/api/druckvorlagen';
	import {
		fetchDruckdaten,
		generatePdfBytes,
		downloadPdfBytes,
		type DruckScope
	} from '$lib/pdf/print';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import {
		Modal,
		ModalHeader,
		ModalBody,
		ModalFooter,
		Button,
		Icon,
		Spinner,
		Input,
		FormGroup,
		Label
	} from '@sveltestrap/sveltestrap';

	interface Props {
		open: boolean;
		dokumentTyp: DokumentTyp;
		scope: DruckScope;
		filename?: string;
		onClose: () => void;
	}
	let { open, dokumentTyp, scope, filename, onClose }: Props = $props();

	let vorlagen = $state<DruckVorlage[]>([]);
	let selectedVorlageId = $state<number | null>(null);
	let inputs = $state<Record<string, unknown>[] | null>(null);
	let pdfBytes = $state<Uint8Array | null>(null);
	let pdfBlobUrl = $state<string | null>(null);
	let loading = $state(false);
	let generating = $state(false);

	function revokeBlobUrl() {
		if (pdfBlobUrl) {
			URL.revokeObjectURL(pdfBlobUrl);
			pdfBlobUrl = null;
		}
	}

	async function load() {
		loading = true;
		vorlagen = [];
		selectedVorlageId = null;
		inputs = null;
		pdfBytes = null;
		revokeBlobUrl();
		try {
			const [vorlagenListe, druckdaten] = await Promise.all([
				druckvorlagenApi.list(auth.accessToken!, dokumentTyp, scope),
				fetchDruckdaten(dokumentTyp, scope, auth.accessToken!)
			]);
			vorlagen = vorlagenListe;
			inputs = druckdaten;
			// Veranstaltungs-Standard (Issue #116) hat Vorrang vor dem globalen ist_standard-
			// Fallback — Dropdown-Wechsel danach bleibt unverändert frei möglich.
			const veranstaltungsStandard = vorlagen.find((v) => v.ist_veranstaltung_standard);
			const standard = vorlagen.find((v) => v.ist_standard);
			selectedVorlageId = (veranstaltungsStandard ?? standard ?? vorlagen[0])?.id ?? null;
			if (selectedVorlageId !== null) await regenerate();
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	async function regenerate() {
		if (selectedVorlageId === null || inputs === null) return;
		generating = true;
		try {
			const vorlage = vorlagen.find((v) => v.id === selectedVorlageId);
			if (!vorlage) return;
			// pdfme ruft intern structuredClone() auf — Svelte 5s $state-Proxy (vorlagen ist
			// $state) lässt sich nicht klonen, daher hier ein reiner Snapshot.
			pdfBytes = await generatePdfBytes(
				$state.snapshot(vorlage.template_json),
				$state.snapshot(inputs)
			);
			revokeBlobUrl();
			pdfBlobUrl = URL.createObjectURL(
				new Blob([new Uint8Array(pdfBytes)], { type: 'application/pdf' })
			);
		} catch (e) {
			toastFromError(e);
		} finally {
			generating = false;
		}
	}

	function onVorlageChange() {
		regenerate();
	}

	function handleDownload() {
		if (pdfBytes) downloadPdfBytes(pdfBytes, filename ?? `${dokumentTyp}.pdf`);
	}

	function handleClose() {
		revokeBlobUrl();
		onClose();
	}

	$effect(() => {
		if (open) {
			// Referenzieren, damit der Effect bei Wechsel des Dokumenttyps/Scope neu lädt.
			void dokumentTyp;
			void scope;
			// untrack: load() liest u.a. auth.accessToken — ohne untrack würde ein
			// Token-Refresh (setzt accessToken neu) diesen Effect erneut auslösen → Endlosschleife.
			untrack(() => load());
		}
	});

	onDestroy(revokeBlobUrl);
</script>

<Modal isOpen={open} toggle={handleClose} size="lg">
	<ModalHeader toggle={handleClose}>{$_('druckvorlagen.modal_title')}</ModalHeader>
	<ModalBody>
		{#if loading}
			<div class="text-center py-5"><Spinner /></div>
		{:else}
			{#if vorlagen.length > 1}
				<FormGroup>
					<Label for="druck-modal-vorlage">{$_('druckvorlagen.vorlage_waehlen')}</Label>
					<Input
						id="druck-modal-vorlage"
						type="select"
						bind:value={selectedVorlageId}
						on:change={onVorlageChange}
					>
						{#each vorlagen as vorlage (vorlage.id)}
							<option value={vorlage.id}>{vorlage.name}</option>
						{/each}
					</Input>
				</FormGroup>
			{/if}
			<div class="druck-modal-preview">
				{#if generating}
					<div class="text-center py-5"><Spinner /></div>
				{:else if pdfBlobUrl}
					<iframe src={pdfBlobUrl} title={$_('druckvorlagen.modal_title')}></iframe>
				{/if}
			</div>
		{/if}
	</ModalBody>
	<ModalFooter>
		<Button color="secondary" onclick={handleClose}>
			<Icon name="x-lg" class="me-1" />{$_('druckvorlagen.back')}
		</Button>
		<Button color="primary" disabled={!pdfBytes} onclick={handleDownload}>
			<Icon name="download" class="me-1" />{$_('druckvorlagen.herunterladen')}
		</Button>
	</ModalFooter>
</Modal>

<style>
	.druck-modal-preview {
		width: 100%;
		height: 65vh;
	}
	.druck-modal-preview iframe {
		width: 100%;
		height: 100%;
		border: 1px solid var(--bs-border-color);
		border-radius: 0.375rem;
	}
</style>
