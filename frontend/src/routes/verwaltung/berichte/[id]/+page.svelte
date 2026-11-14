<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import { homepageApi } from '$lib/api/homepage';
	import { kiApi, type KiEntwurfResponse, type KiStatus } from '$lib/api/ki';
	import { wettkampfApi, type Liga } from '$lib/api/wettkampf';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
		Alert,
		Container,
		Button,
		Spinner,
		Form,
		FormGroup,
		Label,
		Icon
	} from '@sveltestrap/sveltestrap';
	import FormField from '$lib/components/FormField.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import FormFooter from '$lib/components/FormFooter.svelte';
	import RichTextEditor from '$lib/components/RichTextEditor.svelte';
	import KiEntwurfModal from '$lib/components/KiEntwurfModal.svelte';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';

	const ALLOWED_IMAGE_TYPES = [
		'image/jpeg',
		'image/png',
		'image/webp',
		'image/svg+xml',
		'image/gif'
	];
	const MAX_IMAGE_SIZE = 2 * 1024 * 1024;
	const TEASER_MAX = 250;

	const isNew = $derived($page.params.id === 'neu');
	const berichtId = $derived(isNew ? null : Number($page.params.id));
	// Positiver Rollen-Check: Admin hat alle Permissions, daher is_staff || change_liga.
	const canManage = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga'))
	);

	$effect(() => {
		if (auth.initialized && !canManage) goto('/verwaltung');
	});

	let ligen = $state<Liga[]>([]);
	let ligaId = $state('');
	let titel = $state('');
	let teaser = $state('');
	let autor = $state('');
	let text = $state('');
	let veroeffentlichtAm = $state('');
	let quelle = $state('');
	let quelleUrl = $state('');
	let bildUrl = $state<string | null>(null);
	let bearbeiterName = $state<string | null>(null);
	let bearbeitetAm = $state<string | null>(null);

	// KI-Entwurf (Issue #155): Status kommt vom Backend; ohne Einrichtung bleibt der Button weg
	let kiStatus = $state<KiStatus | null>(null);
	let kiOpen = $state(false);
	let kiPending = $state<KiEntwurfResponse | null>(null);
	let kiHinweis = $state(false);

	let loading = $state(true);
	let saving = $state(false);
	let uploadingBild = $state(false);
	let deletingBild = $state(false);
	let fileInput = $state<HTMLInputElement | null>(null);

	function urlOk(v: string): boolean {
		const t = v.trim();
		return t === '' || /^https?:\/\/\S+$/i.test(t);
	}

	const quelleUrlInvalid = $derived(!urlOk(quelleUrl));
	const canSave = $derived(
		!!(ligaId && titel.trim() && autor.trim() && text && veroeffentlichtAm) && !quelleUrlInvalid
	);

	// Vorbelegung des Autors: Benutzername des angemeldeten Users (die App kennt keinen Klarnamen)
	function autorVorschlag(): string {
		return auth.user?.username ?? '';
	}

	function heute(): string {
		return new Date().toLocaleDateString('sv-SE');
	}

	function formatZeitpunkt(d: string): string {
		return new Date(d).toLocaleString('de-DE', {
			day: '2-digit',
			month: '2-digit',
			year: 'numeric',
			hour: '2-digit',
			minute: '2-digit'
		});
	}

	// goto() zwischen zwei IDs (z. B. /neu → /5) mountet die Komponente nicht neu — daher
	// hier den gesamten Formular-State zurücksetzen, bevor geladen wird.
	async function loadData(id: number | null) {
		loading = true;
		ligen = [];
		ligaId = '';
		titel = '';
		teaser = '';
		autor = autorVorschlag();
		text = '';
		veroeffentlichtAm = heute();
		quelle = '';
		quelleUrl = '';
		bildUrl = null;
		bearbeiterName = null;
		bearbeitetAm = null;
		kiOpen = false;
		kiPending = null;
		kiHinweis = false;
		saving = false;
		uploadingBild = false;
		deletingBild = false;
		try {
			// Das Backend liefert Ligaleitern nur die eigenen Ligen, Admins alle.
			ligen = await wettkampfApi.listLigen(auth.accessToken!);
			if (id === null) {
				if (ligen.length === 1) ligaId = String(ligen[0].id);
				return;
			}
			const alle = await homepageApi.getLigaBerichteVerwaltung(auth.accessToken!);
			const b = alle.find((x) => x.id === id);
			if (!b) {
				goto('/verwaltung/berichte');
				return;
			}
			ligaId = String(b.liga_id);
			titel = b.titel;
			teaser = b.teaser ?? '';
			autor = b.autor || autorVorschlag(); // Altbericht ohne Autor: beim Speichern Pflicht
			text = b.text;
			veroeffentlichtAm = b.veroeffentlicht_am;
			quelle = b.quelle;
			quelleUrl = b.quelle_url;
			bildUrl = b.bild_url;
			bearbeiterName = b.zuletzt_bearbeitet_von_name;
			bearbeitetAm = b.zuletzt_bearbeitet_am;
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	$effect(() => {
		const id = berichtId;
		if (auth.initialized && canManage) loadData(id);
	});

	// Status einmal still laden: 403/503/Netzwerkfehler → kein Button, kein Toast
	let kiStatusGeladen = false;
	$effect(() => {
		if (!auth.initialized || !canManage || kiStatusGeladen) return;
		kiStatusGeladen = true;
		kiApi
			.getStatus(auth.accessToken!)
			.then((st) => (kiStatus = st?.enabled ? st : null))
			.catch(() => (kiStatus = null));
	});

	const kiVerfuegbar = $derived(!!(kiStatus?.enabled && ligaId));

	// Titel und Teaser folgen derselben Regel: ein leeres Feld wird gefüllt, „Anfügen“ behält einen
	// vorhandenen Wert, „Überschreiben“ ersetzt ihn, ein leerer KI-Wert überschreibt nie.
	function kiUebernehmen(res: KiEntwurfResponse, modus: 'direkt' | 'anfuegen' | 'ueberschreiben') {
		const kiTitel = (res.titel ?? '').trim();
		const kiTeaser = (res.teaser ?? '').trim();
		if (modus === 'ueberschreiben') {
			text = res.text_html;
			titel = kiTitel || titel;
			teaser = kiTeaser || teaser;
		} else {
			text = modus === 'anfuegen' && text ? text + res.text_html : res.text_html;
			titel = titel.trim() ? titel : kiTitel;
			teaser = teaser.trim() ? teaser : kiTeaser;
		}
		kiHinweis = true;
	}

	function onKiResult(res: KiEntwurfResponse) {
		if (kiStatus) kiStatus = { ...kiStatus, budget_rest: res.budget_rest };
		kiOpen = false;
		const hatText = text.trim() !== '';
		const titelKonflikt = titel.trim() !== '' && (res.titel ?? '').trim() !== '';
		const teaserKonflikt = teaser.trim() !== '' && (res.teaser ?? '').trim() !== '';
		if (hatText || titelKonflikt || teaserKonflikt) {
			kiPending = res; // Auswahl: Anfügen / Überschreiben / Abbrechen
		} else {
			kiUebernehmen(res, 'direkt');
		}
	}

	function kiWahl(modus: 'anfuegen' | 'ueberschreiben') {
		if (kiPending) kiUebernehmen(kiPending, modus);
		kiPending = null;
	}

	async function save(e: Event) {
		e.preventDefault();
		if (!canSave) {
			if (!text) toasts.error($_('berichteadmin.text_required'));
			return;
		}
		saving = true;
		try {
			const payload = {
				liga_id: Number(ligaId),
				titel: titel.trim(),
				teaser: teaser.trim(),
				autor: autor.trim(),
				text,
				veroeffentlicht_am: veroeffentlichtAm,
				quelle: quelle.trim(),
				quelle_url: quelleUrl.trim()
			};
			if (isNew) {
				await homepageApi.createLigaBericht(auth.accessToken!, payload);
				toasts.success($_('berichteadmin.created'));
				goto('/verwaltung/berichte');
			} else {
				const updated = await homepageApi.updateLigaBericht(auth.accessToken!, berichtId!, payload);
				titel = updated.titel;
				teaser = updated.teaser ?? '';
				autor = updated.autor || autor;
				text = updated.text;
				veroeffentlichtAm = updated.veroeffentlicht_am;
				quelle = updated.quelle;
				quelleUrl = updated.quelle_url;
				ligaId = String(updated.liga_id);
				bearbeiterName = updated.zuletzt_bearbeitet_von_name;
				bearbeitetAm = updated.zuletzt_bearbeitet_am;
				toasts.success($_('berichteadmin.saved'));
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			saving = false;
		}
	}

	async function onBildSelected(e: Event) {
		const input = e.target as HTMLInputElement;
		const file = input.files?.[0];
		if (!file || !berichtId) return;
		if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
			toasts.error($_('berichteadmin.bild_error_type'));
			input.value = '';
			return;
		}
		if (file.size > MAX_IMAGE_SIZE) {
			toasts.error($_('berichteadmin.bild_error_size'));
			input.value = '';
			return;
		}
		uploadingBild = true;
		try {
			const result = await homepageApi.uploadLigaBerichtBild(auth.accessToken!, berichtId, file);
			bildUrl = result.bild_url;
		} catch (err) {
			toastFromError(err);
		} finally {
			uploadingBild = false;
			if (fileInput) fileInput.value = '';
		}
	}

	async function removeBild() {
		if (!berichtId) return;
		deletingBild = true;
		try {
			await homepageApi.deleteLigaBerichtBild(auth.accessToken!, berichtId);
			bildUrl = null;
		} catch (e) {
			toastFromError(e);
		} finally {
			deletingBild = false;
		}
	}
</script>

<svelte:head>
	<title
		>{isNew ? $_('berichteadmin.create_title') : $_('berichteadmin.edit_title')} – BSApp - Bennu</title
	>
</svelte:head>

<Container class="py-4" xl>
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('berichteadmin.title'), href: '/verwaltung/berichte' },
			{ label: isNew ? $_('berichteadmin.create_title') : titel || '…' }
		]}
	/>
	<h1 class="h4 mb-2">
		{isNew ? $_('berichteadmin.create_title') : $_('berichteadmin.edit_title')}
	</h1>
	{#if !isNew && !loading && bearbeitetAm}
		<p class="text-muted small mb-4" id="zuletzt-bearbeitet">
			{$_('berichteadmin.zuletzt_bearbeitet', {
				values: {
					name: bearbeiterName ?? $_('berichteadmin.unbekannt'),
					datum: formatZeitpunkt(bearbeitetAm)
				}
			})}
		</p>
	{:else}
		<div class="mb-4"></div>
	{/if}

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<Form onsubmit={save}>
			<FormGroup class="mb-3">
				<Label for="liga">{$_('berichteadmin.liga')}</Label>
				<select
					id="liga"
					class="form-select"
					style="max-width: 420px"
					value={ligaId}
					onchange={(e) => (ligaId = e.currentTarget.value)}
					required
				>
					<option value="" disabled>{$_('berichteadmin.liga_waehlen')}</option>
					{#each ligen as l (l.id)}
						<option value={String(l.id)}>{l.name}</option>
					{/each}
				</select>
			</FormGroup>

			<FormField
				id="titel"
				label={$_('berichteadmin.titel')}
				bind:value={titel}
				placeholder={$_('berichteadmin.titel_placeholder')}
				maxlength={150}
				required
				icon="newspaper"
			/>

			<FormField
				id="autor"
				label={$_('berichteadmin.autor')}
				bind:value={autor}
				placeholder={$_('berichteadmin.autor_placeholder')}
				maxlength={100}
				required
				icon="person"
			/>
			<div class="form-text mb-3 mt-n2" id="autor-hinweis">{$_('berichteadmin.autor_hint')}</div>

			<FormGroup class="mb-3">
				<Label for="teaser">{$_('berichteadmin.teaser')}</Label>
				<textarea
					id="teaser"
					class="form-control"
					rows="2"
					maxlength={TEASER_MAX}
					placeholder={$_('berichteadmin.teaser_placeholder')}
					bind:value={teaser}
				></textarea>
				<div class="form-text d-flex justify-content-between gap-3">
					<span>{$_('berichteadmin.teaser_hint')}</span>
					<span id="teaser-zaehler" class="text-nowrap">{teaser.length} / {TEASER_MAX}</span>
				</div>
			</FormGroup>

			<FormGroup class="mb-3">
				<Label for="veroeffentlicht_am">{$_('berichteadmin.datum')}</Label>
				<input
					id="veroeffentlicht_am"
					type="date"
					class="form-control"
					style="max-width: 220px"
					bind:value={veroeffentlichtAm}
					required
				/>
				<div class="form-text">{$_('berichteadmin.datum_hint')}</div>
			</FormGroup>

			<FormGroup class="mb-3">
				<div class="d-flex justify-content-between align-items-center mb-1">
					<div class="form-label mb-0">{$_('berichteadmin.text')}</div>
					{#if kiVerfuegbar}
						<Button
							id="ki-entwurf-button"
							color="primary"
							size="sm"
							type="button"
							title={$_('ki.button_title')}
							onclick={() => (kiOpen = true)}
						>
							<Icon name="stars" class="me-1" />{$_('ki.button')}
						</Button>
					{/if}
				</div>
				<RichTextEditor bind:value={text} />
				{#if kiHinweis}
					<Alert color="info" class="d-flex gap-2 align-items-start mt-2 mb-0" id="ki-hinweis">
						<Icon name="info-circle-fill" class="flex-shrink-0 mt-1" />
						<div>{$_('ki.hinweis_ki')}</div>
					</Alert>
				{/if}
			</FormGroup>

			<FormField
				id="quelle"
				label={$_('berichteadmin.quelle')}
				bind:value={quelle}
				placeholder={$_('berichteadmin.quelle_placeholder')}
				maxlength={150}
				icon="journal-text"
			/>

			<FormGroup class="mb-4">
				<Label for="quelle_url">{$_('berichteadmin.quelle_url')}</Label>
				<input
					id="quelle_url"
					type="url"
					class="form-control"
					class:is-invalid={quelleUrlInvalid}
					maxlength="200"
					placeholder="https://"
					bind:value={quelleUrl}
				/>
				{#if quelleUrlInvalid}
					<div class="invalid-feedback">{$_('berichteadmin.quelle_url_invalid')}</div>
				{:else}
					<div class="form-text">{$_('berichteadmin.quelle_url_hint')}</div>
				{/if}
			</FormGroup>

			<Alert color="warning" class="d-flex gap-3 align-items-start mb-0 mt-4" id="haftung-hinweis">
				<Icon name="exclamation-triangle-fill" class="fs-4 flex-shrink-0" />
				<div>
					<div class="fw-bold mb-1">{$_('berichteadmin.haftung_titel')}</div>
					<div>{$_('berichteadmin.haftung_hinweis')}</div>
				</div>
			</Alert>
			<FormFooter
				{saving}
				disabled={!canSave}
				cancelHref="/verwaltung/berichte"
				saveLabel={$_('vereine.save')}
				cancelLabel={$_('vereine.cancel')}
			/>
		</Form>

		<div class="card border-0 shadow-sm mt-4">
			<div class="card-header bg-transparent fw-semibold">
				<Icon name="image" class="me-1" />{$_('berichteadmin.bild_title')}
			</div>
			<div class="card-body">
				{#if isNew}
					<p class="text-muted small mb-0">{$_('berichteadmin.bild_nach_speichern')}</p>
				{:else}
					<div class="d-flex align-items-center gap-4 flex-wrap">
						{#if bildUrl}
							<img
								src={bildUrl}
								alt={titel}
								id="bericht-bild-vorschau"
								style="width:100px;height:100px;object-fit:cover;"
								class="rounded"
							/>
						{:else}
							<div
								class="text-muted"
								style="width:100px;height:100px;display:flex;align-items:center;justify-content:center;border:2px dashed var(--bs-border-color);border-radius:8px;"
							>
								<Icon name="image" style="font-size:2.5rem;" />
							</div>
						{/if}
						<div>
							<p class="text-muted small mb-2">{$_('berichteadmin.bild_hint')}</p>
							<div class="d-flex gap-2 flex-wrap">
								<label class="btn btn-success btn-sm mb-0" class:disabled={uploadingBild}>
									{#if uploadingBild}
										<Spinner size="sm" class="me-1" />
									{:else}
										<Icon name="upload" class="me-1" />
									{/if}
									{$_('berichteadmin.bild_upload')}
									<input
										type="file"
										accept="image/jpeg,image/png,image/webp,image/svg+xml,image/gif"
										class="d-none"
										bind:this={fileInput}
										onchange={onBildSelected}
									/>
								</label>
								{#if bildUrl}
									<Button color="danger" size="sm" disabled={deletingBild} onclick={removeBild}>
										{#if deletingBild}
											<Spinner size="sm" class="me-1" />
										{:else}
											<Icon name="trash" class="me-1" />
										{/if}
										{$_('berichteadmin.bild_delete')}
									</Button>
								{/if}
							</div>
						</div>
					</div>
				{/if}
			</div>
		</div>
	{/if}
</Container>

{#if kiStatus && ligaId}
	<KiEntwurfModal
		open={kiOpen}
		ligaId={Number(ligaId)}
		status={kiStatus}
		onClose={() => (kiOpen = false)}
		onResult={onKiResult}
	/>
{/if}

<ConfirmModal
	open={kiPending !== null}
	title={$_('ki.uebernehmen_title')}
	message={$_('ki.uebernehmen_text')}
	confirmLabel={$_('ki.ueberschreiben')}
	confirmColor="warning"
	confirmIcon="arrow-repeat"
	secondaryLabel={$_('ki.anfuegen')}
	secondaryColor="primary"
	secondaryIcon="plus-lg"
	onSecondary={() => kiWahl('anfuegen')}
	onConfirm={() => kiWahl('ueberschreiben')}
	onCancel={() => (kiPending = null)}
/>
