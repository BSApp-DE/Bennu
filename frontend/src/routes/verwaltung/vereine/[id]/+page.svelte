<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import {
		vereineApi,
		type Region,
		type VereinBenutzer,
		type VereinsEinladung
	} from '$lib/api/vereinsverwaltung';
	import { wettkampfApi, type Mannschaft, type Disziplin } from '$lib/api/wettkampf';
	import type { DokumentTyp } from '$lib/api/druckvorlagen';
	import { einstellungen } from '$lib/stores/einstellungen.svelte';
	import { APIError } from '$lib/api/client';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import FormFooter from '$lib/components/FormFooter.svelte';
	import {
		Container,
		Card,
		CardBody,
		CardHeader,
		Form,
		FormGroup,
		Label,
		Input,
		Button,
		Spinner,
		Icon
	} from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import DruckModal from '$lib/components/DruckModal.svelte';
	import MannschaftenTable from '$lib/components/MannschaftenTable.svelte';
	import RichTextEditor from '$lib/components/RichTextEditor.svelte';

	const routeId = $derived($page.params.id);
	const isNew = $derived(routeId === 'neu');
	const vereinId = $derived(isNew ? null : Number(routeId));

	const canWrite = $derived(
		isNew
			? !!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.add_verein'))
			: !!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.change_verein'))
	);
	const canManageMannschaften = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.add_mannschaft'))
	);

	$effect(() => {
		if (auth.initialized && !canWrite) goto('/verwaltung/vereine');
	});

	// ── Stammdaten ────────────────────────────────────────────────────────────
	let name = $state('');
	let identifierSuffix = $state('');
	let regionId = $state<number | null>(null);
	let website = $state('');
	let description = $state('');
	let email = $state('');
	let gegruendet = $state<number | null>(null);

	let regionen = $state<Region[]>([]);
	let loading = $state(true);
	let saving = $state(false);

	// Regionskürzel als Prefix — wird live aus dem ausgewählten Dropdown abgeleitet
	const identifierPrefix = $derived(
		regionen.find((r) => r.id === regionId)?.region_full_abbreviation ?? ''
	);

	// ── Logo ─────────────────────────────────────────────────────────────────
	let logoUrl = $state<string | null>(null);
	let uploadingLogo = $state(false);
	let deletingLogo = $state(false);
	let fileInput = $state<HTMLInputElement | null>(null);

	async function onLogoFileSelected(e: Event) {
		const file = (e.target as HTMLInputElement).files?.[0];
		if (!file || !vereinId) return;
		if (file.size > 2 * 1024 * 1024) {
			toasts.error($_('vereine.logo_error_size'));
			if (fileInput) fileInput.value = '';
			return;
		}
		uploadingLogo = true;
		try {
			const updated = await vereineApi.uploadLogo(auth.accessToken!, vereinId, file);
			logoUrl = updated.logo_url;
		} catch (e) {
			toastFromError(e);
		} finally {
			uploadingLogo = false;
			if (fileInput) fileInput.value = '';
		}
	}

	async function removeLogo() {
		if (!vereinId) return;
		deletingLogo = true;
		try {
			await vereineApi.deleteLogo(auth.accessToken!, vereinId);
			logoUrl = null;
		} catch (e) {
			toastFromError(e);
		} finally {
			deletingLogo = false;
		}
	}

	// ── Mannschaften ──────────────────────────────────────────────────────────
	// Startet mit dem aktuellen Sportjahr aus den zentralen Einstellungen
	let mannschaftJahr = $state(einstellungen.aktuellesSportjahr);
	let mannschaften = $state<Mannschaft[]>([]);
	let mannschaftenLoading = $state(false);
	let creatingMannschaft = $state(false);
	let deleteMannschaftTarget = $state<Mannschaft | null>(null);
	let deletingMannschaft = $state(false);
	let disziplinen = $state<Disziplin[]>([]);
	let neueMannschaftDisziplinId = $state<number | null>(null);

	const canDownloadMannschaftPdf = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_mannschaft'))
	);

	onMount(async () => {
		if (!auth.initialized) return;
		await loadData();
	});

	$effect(() => {
		if (auth.initialized && canWrite && loading) {
			loadData();
		}
	});

	async function loadData() {
		loading = true;
		try {
			regionen = await vereineApi.listRegionen(auth.accessToken!, { leaf_only: true });
			if (!isNew) {
				const v = await vereineApi.getVerein(auth.accessToken!, Number(routeId));
				name = v.name;
				regionId = v.region_id;
				// Identifier in Prefix (Regionskürzel) + Suffix (eigener Teil) aufteilen
				const prefix = v.region_full_abbreviation;
				identifierSuffix = v.identifier.startsWith(prefix)
					? v.identifier.slice(prefix.length)
					: v.identifier;
				website = v.website;
				description = v.description;
				email = v.email;
				gegruendet = v.founded;
				logoUrl = v.logo_url;
			} else {
				regionId = regionen[0]?.id ?? null;
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	async function save() {
		if (!regionId) return;
		saving = true;
		try {
			const data = {
				name,
				identifier: identifierPrefix + identifierSuffix,
				region_id: regionId,
				website,
				description,
				email,
				gegruendet
			};
			if (isNew) {
				await vereineApi.createVerein(auth.accessToken!, data);
			} else {
				await vereineApi.updateVerein(auth.accessToken!, Number(routeId), data);
			}
			goto('/verwaltung/vereine');
		} catch (e) {
			if (e instanceof APIError && e.status === 409) {
				toasts.error($_('vereine.error_duplicate'));
			} else {
				toastFromError(e);
			}
		} finally {
			saving = false;
		}
	}

	// ── Mannschaften-Funktionen ───────────────────────────────────────────────

	async function loadMannschaften() {
		if (!vereinId) return;
		mannschaftenLoading = true;
		try {
			mannschaften = await wettkampfApi.listMannschaften(auth.accessToken!, {
				club_id: vereinId,
				sport_year: mannschaftJahr
			});
		} catch (e) {
			toastFromError(e);
		} finally {
			mannschaftenLoading = false;
		}
	}

	async function createMannschaft() {
		if (!vereinId || !neueMannschaftDisziplinId) return;
		creatingMannschaft = true;
		try {
			const m = await wettkampfApi.createMannschaft(auth.accessToken!, {
				club_id: vereinId,
				// Immer das zentral gesetzte Sportjahr verwenden — nicht das Ansicht-Jahr
				sport_year: einstellungen.aktuellesSportjahr,
				discipline_id: neueMannschaftDisziplinId
			});
			// Neue Mannschaft direkt anhängen, Liste neu laden für korrekte Nummerierung
			mannschaften = [...mannschaften, m];
			await loadMannschaften();
		} catch (e) {
			toastFromError(e);
		} finally {
			creatingMannschaft = false;
		}
	}

	async function confirmDeleteMannschaft() {
		if (!deleteMannschaftTarget) return;
		deletingMannschaft = true;
		try {
			await wettkampfApi.deleteMannschaft(auth.accessToken!, deleteMannschaftTarget.id);
			deleteMannschaftTarget = null;
			// Nummerierung neu laden, da Backend nach Löschen renummeriert
			await loadMannschaften();
		} catch (e) {
			toastFromError(e);
			deleteMannschaftTarget = null;
		} finally {
			deletingMannschaft = false;
		}
	}

	// rueckennummern + lizenzen laufen bereits über die neue PDFme-Engine (DruckModal statt
	// Direkt-Download) — null = Modal geschlossen, sonst gewählte Mannschaft + Dokumenttyp
	let druckModalMannschaft = $state<{ id: number; dokumentTyp: DokumentTyp } | null>(null);

	// Sobald der Einstellungen-Store geladen ist, Standard-Jahr anpassen (falls noch kein Jahreswechsel)
	$effect(() => {
		if (einstellungen.loaded) mannschaftJahr = einstellungen.aktuellesSportjahr;
	});

	// Lädt Mannschaften wenn Verein-Seite geladen ist und Jahr sich ändert
	$effect(() => {
		if (!isNew && auth.initialized) loadMannschaften();
	});

	// Disziplinen für das "Neue Mannschaft"-Dropdown einmalig laden, Default = "Recurve"
	$effect(() => {
		if (!isNew && auth.initialized && disziplinen.length === 0) {
			wettkampfApi
				.listDisziplinen(auth.accessToken!)
				.then((d) => {
					disziplinen = d;
					neueMannschaftDisziplinId = (d.find((x) => x.name === 'Recurve') ?? d[0])?.id ?? null;
				})
				.catch(toastFromError);
		}
	});

	// Neu laden bei Jahreswechsel
	$effect(() => {
		mannschaftJahr; // tracked dependency
		if (!isNew && auth.initialized && !loading) loadMannschaften();
	});

	// ── Benutzer-Zuordnung ────────────────────────────────────────────────────
	// Sportleiter darf für seinen eigenen Verein einladen (Backend prüft mitarbeiter-Zugehörigkeit)
	const canManageBenutzer = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission('wettkampf.change_liga') ||
			auth.hasPermission('vereinsverwaltung.manage_own_verein')
		)
	);

	// "Sportleiter/Ausrichter anschreiben"-Buttons (Issue #132) — nur Ligaleiter/Admin, nicht
	// der Sportleiter selbst (der Regions-Scope wird ohnehin serverseitig über
	// GET /nachrichten/verein-empfaenger erzwungen).
	const canMessageVereinsrollen = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga'))
	);

	let vereinBenutzer = $state<VereinBenutzer[]>([]);
	let benutzerLoading = $state(false);
	let removingBenutzerId = $state<number | null>(null);
	let removeBenutzerTarget = $state<VereinBenutzer | null>(null);

	// Offene Einladungen (Issue #52) — noch nicht angenommene Einladungen sichtbar
	// machen, damit z.B. am nächsten Tag erkennbar ist, ob eine E-Mail-Adresse
	// bereits eingeladen wurde (kein versehentliches Doppel-Einladen).
	let vereinEinladungen = $state<VereinsEinladung[]>([]);
	let einladungenLoading = $state(false);
	let widerrufendId = $state<number | null>(null);

	// Einladungs-Formular
	let einladungEmail = $state('');
	let einladungRolle = $state('Sportleiter');
	let sendingEinladung = $state(false);

	// Clientseitige E-Mail-Validierung: gegen den ungetrimmten Wert prüfen, damit
	// führende/nachfolgende Leerzeichen selbst als ungültig erkannt werden (\S
	// erlaubt links/rechts vom @ kein Leerzeichen — ein Trim davor würde genau
	// diese Prüfung wieder aushebeln).
	const EMAIL_PATTERN = /^\S+@\S+\.\S+$/;
	const einladungEmailValid = $derived(EMAIL_PATTERN.test(einladungEmail));

	async function loadBenutzer() {
		if (!vereinId) return;
		benutzerLoading = true;
		try {
			vereinBenutzer = await vereineApi.listVereinBenutzer(auth.accessToken!, vereinId);
		} catch {
			// Sportleiter ohne Vereins-Zugehörigkeit → 403 ist erwartbar
		} finally {
			benutzerLoading = false;
		}
	}

	async function loadEinladungen() {
		if (!vereinId) return;
		einladungenLoading = true;
		try {
			vereinEinladungen = await vereineApi.listVereinEinladungen(auth.accessToken!, vereinId);
		} catch {
			// Sportleiter ohne Vereins-Zugehörigkeit → 403 ist erwartbar
		} finally {
			einladungenLoading = false;
		}
	}

	async function sendeEinladung() {
		if (!vereinId || !einladungEmail.trim() || !einladungEmailValid) return;
		sendingEinladung = true;
		try {
			const result = await vereineApi.einladen(
				auth.accessToken!,
				vereinId,
				einladungEmail.trim(),
				einladungRolle
			);
			if (result.status === 'zugeordnet') {
				toasts.success($_('vereine.einladung_success_zugeordnet'));
				await loadBenutzer();
			} else {
				toasts.success($_('vereine.einladung_success_eingeladen'));
				await loadEinladungen();
			}
			einladungEmail = '';
		} catch (e) {
			toastFromError(e);
		} finally {
			sendingEinladung = false;
		}
	}

	async function removeBenutzer(userId: number) {
		if (!vereinId) return;
		removingBenutzerId = userId;
		try {
			await vereineApi.removeVereinBenutzer(auth.accessToken!, vereinId, userId);
			vereinBenutzer = vereinBenutzer.filter((u) => u.id !== userId);
		} catch (e) {
			toastFromError(e);
		} finally {
			removingBenutzerId = null;
		}
	}

	async function confirmRemoveBenutzer() {
		const target = removeBenutzerTarget;
		if (!target) return;
		await removeBenutzer(target.id);
		removeBenutzerTarget = null;
	}

	async function widerrufeEinladung(einladungId: number) {
		if (!vereinId) return;
		widerrufendId = einladungId;
		try {
			await vereineApi.widerrufeEinladung(auth.accessToken!, vereinId, einladungId);
			vereinEinladungen = vereinEinladungen.filter((e) => e.id !== einladungId);
			toasts.success($_('vereine.einladung_widerrufen_success'));
		} catch (e) {
			toastFromError(e);
		} finally {
			widerrufendId = null;
		}
	}

	$effect(() => {
		if (!isNew && auth.initialized && canManageBenutzer) {
			loadBenutzer();
			loadEinladungen();
		}
	});
</script>

<Container class="py-4" xl>
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('vereine.title'), href: '/verwaltung/vereine' },
			{ label: isNew ? $_('vereine.create_title') : name || '…' }
		]}
	/>

	<Card>
		<CardHeader>
			<h5 class="mb-0">
				{isNew ? $_('vereine.create_title') : $_('vereine.edit_title')}
			</h5>
		</CardHeader>
		<CardBody>
			{#if loading}
				<div class="text-center py-4">
					<Spinner />
				</div>
			{:else}
				<Form
					onsubmit={(e) => {
						e.preventDefault();
						save();
					}}
				>
					<FormGroup>
						<Label for="name">{$_('vereine.name')} *</Label>
						<Input
							id="name"
							type="text"
							bind:value={name}
							placeholder={$_('vereine.name_placeholder')}
							required
							pattern="(?=.*[A-Za-zäÄüÜöÖß])[A-Za-zäÄüÜöÖß0-9 \-\.]{'{1,50}'}"
							maxlength={50}
						/>
					</FormGroup>

					<FormGroup>
						<Label for="identifier">{$_('vereine.identifier')} *</Label>
						<Input
							id="identifier"
							type="text"
							bind:value={identifierSuffix}
							placeholder={$_('vereine.identifier_placeholder')}
							required
							pattern="[A-Z0-9]{'{1,20}'}"
							maxlength={20}
							style="font-family: monospace"
						/>
						<div class="form-text text-muted">{$_('vereine.identifier_hint')}</div>
					</FormGroup>

					<FormGroup>
						<Label for="region">{$_('vereine.region')} *</Label>
						<Input id="region" type="select" bind:value={regionId} required>
							{#each regionen as r (r.id)}
								<option value={r.id}>{r.region_name}</option>
							{/each}
						</Input>
					</FormGroup>

					<FormGroup>
						<Label for="website">{$_('vereine.website')}</Label>
						<Input
							id="website"
							type="url"
							bind:value={website}
							placeholder={$_('vereine.website_placeholder')}
						/>
					</FormGroup>

					<FormGroup>
						<Label for="email">{$_('vereine.email')}</Label>
						<Input
							id="email"
							type="email"
							bind:value={email}
							placeholder={$_('vereine.email_placeholder')}
						/>
					</FormGroup>

					<FormGroup>
						<Label for="gegruendet">{$_('vereine.gegruendet')}</Label>
						<Input
							id="gegruendet"
							type="number"
							bind:value={gegruendet}
							placeholder={$_('vereine.gegruendet_placeholder')}
							min={1000}
							max={2100}
						/>
					</FormGroup>

					<FormGroup>
						<Label>{$_('vereine.description')}</Label>
						<RichTextEditor bind:value={description} />
					</FormGroup>

					<FormFooter
						{saving}
						disabled={!name || !identifierSuffix || !regionId}
						cancelHref="/verwaltung/vereine"
						saveLabel={$_('vereine.save')}
						savingLabel={$_('vereine.saving')}
						cancelLabel={$_('vereine.cancel')}
					/>
				</Form>
			{/if}
		</CardBody>
	</Card>

	<!-- ── Logo (nur bei bestehendem Verein) ─────────────────────────────────── -->
	{#if !isNew}
		<Card class="mt-4">
			<CardHeader class="fw-semibold">
				<Icon name="image" class="me-1" />{$_('vereine.logo_title')}
			</CardHeader>
			<CardBody>
				<div class="d-flex align-items-center gap-4 flex-wrap">
					<!-- Vorschau -->
					<div
						class="logo-preview border rounded d-flex align-items-center justify-content-center bg-light"
					>
						{#if logoUrl}
							<img src={logoUrl} alt={name} class="logo-img" />
						{:else}
							<Icon name="shield" class="text-secondary" style="font-size: 3rem;" />
						{/if}
					</div>

					<!-- Aktionen -->
					<div class="d-flex flex-column gap-2">
						<input
							bind:this={fileInput}
							type="file"
							accept="image/jpeg,image/png,image/webp,image/svg+xml,image/gif"
							class="d-none"
							onchange={onLogoFileSelected}
						/>
						<Button
							color="success"
							size="sm"
							disabled={uploadingLogo}
							onclick={() => fileInput?.click()}
						>
							{#if uploadingLogo}
								<Spinner size="sm" class="me-1" />
							{:else}
								<Icon name="upload" class="me-1" />
							{/if}
							{$_('vereine.logo_upload')}
						</Button>
						{#if logoUrl}
							<Button color="outline-danger" size="sm" disabled={deletingLogo} onclick={removeLogo}>
								{#if deletingLogo}
									<Spinner size="sm" class="me-1" />
								{:else}
									<Icon name="trash" class="me-1" />
								{/if}
								{$_('vereine.logo_delete')}
							</Button>
						{/if}
						<p class="text-muted small mb-0">{$_('vereine.logo_hint')}</p>
					</div>
				</div>
			</CardBody>
		</Card>
	{/if}

	<!-- ── Mannschaften (nur bei bestehendem Verein) ─────────────────────────── -->
	{#if !isNew}
		<Card class="mt-4">
			<CardHeader class="d-flex justify-content-between align-items-center flex-wrap gap-2">
				<span class="fw-semibold"
					><Icon name="people-fill" class="me-1" />{$_('mannschaften.title')}</span
				>
				<div class="d-flex align-items-center gap-2">
					<!-- Sportjahr-Wechsler: bestimmt welche Mannschaften angezeigt werden -->
					<select class="form-select form-select-sm" style="width:auto" bind:value={mannschaftJahr}>
						{#each Array.from({ length: 5 }, (_, i) => einstellungen.aktuellesSportjahr - i) as y (y)}
							<option value={y}>{y}</option>
						{/each}
					</select>
					{#if canManageMannschaften}
						<select
							class="form-select form-select-sm"
							style="width:auto"
							aria-label={$_('mannschaften.wettkampfklasse')}
							bind:value={neueMannschaftDisziplinId}
						>
							{#each disziplinen as d (d.id)}
								<option value={d.id}>{d.name}</option>
							{/each}
						</select>
						<Button
							color="success"
							size="sm"
							onclick={createMannschaft}
							disabled={creatingMannschaft || !neueMannschaftDisziplinId}
						>
							{#if creatingMannschaft}<Spinner size="sm" class="me-1" />{:else}<Icon
									name="plus-lg"
									class="me-1"
								/>{/if}
							{$_('mannschaften.new')}
						</Button>
					{/if}
				</div>
			</CardHeader>
			<CardBody class="p-0">
				<MannschaftenTable
					{mannschaften}
					card={false}
					loading={mannschaftenLoading}
					showVerein={false}
					canManage={canManageMannschaften}
					canDownloadPdf={canDownloadMannschaftPdf}
					onDownloadLizenzen={(m) => (druckModalMannschaft = { id: m.id, dokumentTyp: 'lizenzen' })}
					onDownloadRueckennummern={(m) =>
						(druckModalMannschaft = { id: m.id, dokumentTyp: 'rueckennummern' })}
					onDelete={(m) => (deleteMannschaftTarget = m)}
				/>
			</CardBody>
		</Card>
	{/if}

	<!-- ── Benutzer-Zuordnung (nur bei bestehendem Verein, für Berechtigte) ──── -->
	{#if !isNew && canManageBenutzer}
		<Card class="mt-4">
			<CardHeader class="d-flex justify-content-between align-items-center flex-wrap gap-2">
				<span class="fw-semibold">
					<Icon name="person-badge" class="me-1" />{$_('vereine.benutzer_title')}
				</span>
				{#if canMessageVereinsrollen && vereinId}
					<div class="d-flex gap-2">
						<Button
							color="outline-primary"
							size="sm"
							href={`/nachrichten/neu?verein_id=${vereinId}&empfaengerrolle=sportleiter`}
						>
							<Icon name="envelope" class="me-1" />{$_('nachrichten.anschreiben_sportleiter')}
						</Button>
						<Button
							color="outline-primary"
							size="sm"
							href={`/nachrichten/neu?verein_id=${vereinId}&empfaengerrolle=ausrichter`}
						>
							<Icon name="envelope" class="me-1" />{$_('nachrichten.anschreiben_ausrichter')}
						</Button>
					</div>
				{/if}
			</CardHeader>
			<CardBody>
				{#if benutzerLoading}
					<div class="text-center py-3"><Spinner /></div>
				{:else}
					{#if vereinBenutzer.length === 0}
						<p class="text-muted small mb-3">{$_('vereine.benutzer_none')}</p>
					{:else}
						<ul class="list-group list-group-flush mb-3">
							{#each vereinBenutzer as u (u.id)}
								<li class="list-group-item d-flex align-items-center gap-2 px-0">
									<Icon name="person-circle" class="text-secondary flex-shrink-0" />
									<div class="flex-grow-1">
										<span class="fw-semibold">{u.username}</span>
										<span class="text-muted small ms-2">{u.email}</span>
										{#if u.groups.length}
											<div class="d-flex flex-wrap gap-1 mt-1">
												{#each u.groups as g (g)}
													<span class="badge bg-secondary-subtle text-secondary-emphasis">{g}</span>
												{/each}
											</div>
										{/if}
									</div>
									<Button
										id="remove-benutzer-{u.id}"
										color="outline-danger"
										size="sm"
										disabled={removingBenutzerId === u.id}
										onclick={() => (removeBenutzerTarget = u)}
										title={$_('vereine.benutzer_remove')}
									>
										{#if removingBenutzerId === u.id}
											<Spinner size="sm" />
										{:else}
											<Icon name="x-lg" />
										{/if}
									</Button>
								</li>
							{/each}
						</ul>
					{/if}

					<h3 class="h6 mt-4 mb-2">{$_('vereine.einladungen_title')}</h3>
					{#if einladungenLoading}
						<div class="text-center py-3"><Spinner size="sm" /></div>
					{:else if vereinEinladungen.length === 0}
						<p class="text-muted small mb-3">{$_('vereine.einladungen_none')}</p>
					{:else}
						<ul class="list-group list-group-flush mb-3">
							{#each vereinEinladungen as einladung (einladung.id)}
								<li class="list-group-item d-flex align-items-center gap-2 px-0">
									<Icon name="envelope" class="text-secondary flex-shrink-0" />
									<div class="flex-grow-1">
										<span class="fw-semibold">{einladung.email}</span>
										<span class="badge bg-secondary-subtle text-secondary-emphasis ms-2"
											>{einladung.role}</span
										>
										<div class="text-muted small">
											{new Date(einladung.created_at).toLocaleDateString('de-DE')}
										</div>
									</div>
									<Button
										id="widerrufe-einladung-{einladung.id}"
										color="outline-danger"
										size="sm"
										disabled={widerrufendId === einladung.id}
										onclick={() => widerrufeEinladung(einladung.id)}
										title={$_('vereine.einladung_widerrufen')}
									>
										{#if widerrufendId === einladung.id}
											<Spinner size="sm" />
										{:else}
											<Icon name="x-lg" />
										{/if}
									</Button>
								</li>
							{/each}
						</ul>
					{/if}

					<div class="d-flex gap-2 align-items-end flex-wrap mt-2">
						<div class="flex-grow-1" style="min-width:200px">
							<label class="form-label small mb-1">{$_('vereine.einladung_email')}</label>
							<input
								type="email"
								class="form-control form-control-sm"
								class:is-invalid={einladungEmail.length > 0 && !einladungEmailValid}
								placeholder={$_('vereine.einladung_email_placeholder')}
								bind:value={einladungEmail}
							/>
							{#if einladungEmail.length > 0 && !einladungEmailValid}
								<div class="invalid-feedback d-block">
									{$_('vereine.einladung_invalid_email')}
								</div>
							{/if}
						</div>
						<div style="min-width:140px">
							<label class="form-label small mb-1">{$_('vereine.einladung_rolle')}</label>
							<select class="form-select form-select-sm" bind:value={einladungRolle}>
								<option value="Sportleiter">Sportleiter</option>
								<option value="Ausrichter">Ausrichter</option>
							</select>
						</div>
						<Button
							color="success"
							size="sm"
							disabled={!einladungEmail.trim() || !einladungEmailValid || sendingEinladung}
							onclick={sendeEinladung}
						>
							{#if sendingEinladung}
								<Spinner size="sm" class="me-1" />{$_('vereine.einladung_sending')}
							{:else}
								<Icon name="envelope-plus" class="me-1" />{$_('vereine.einladung_senden')}
							{/if}
						</Button>
					</div>
				{/if}
			</CardBody>
		</Card>
	{/if}
</Container>

<ConfirmModal
	open={deleteMannschaftTarget !== null}
	title={$_('mannschaften.confirm_delete_title')}
	message={$_('mannschaften.confirm_delete', {
		values: { nummer: deleteMannschaftTarget?.number ?? '' }
	})}
	loading={deletingMannschaft}
	onConfirm={confirmDeleteMannschaft}
	onCancel={() => (deleteMannschaftTarget = null)}
/>

<ConfirmModal
	open={removeBenutzerTarget !== null}
	title={$_('vereine.benutzer_remove_confirm_title')}
	message={$_(
		removeBenutzerTarget?.groups.length
			? 'vereine.benutzer_remove_confirm_roles'
			: 'vereine.benutzer_remove_confirm',
		{
			values: {
				username: removeBenutzerTarget?.username ?? '',
				roles: removeBenutzerTarget?.groups.join(', ') ?? '',
				verein: name
			}
		}
	)}
	confirmLabel={$_('vereine.benutzer_remove_confirm_label')}
	confirmIcon="person-dash"
	loading={removingBenutzerId !== null}
	onConfirm={confirmRemoveBenutzer}
	onCancel={() => (removeBenutzerTarget = null)}
/>

{#if druckModalMannschaft !== null}
	<DruckModal
		open={true}
		dokumentTyp={druckModalMannschaft.dokumentTyp}
		scope={{ type: 'mannschaft', id: druckModalMannschaft.id }}
		filename="{druckModalMannschaft.dokumentTyp}.pdf"
		onClose={() => (druckModalMannschaft = null)}
	/>
{/if}

<style>
	.logo-preview {
		width: 100px;
		height: 100px;
		flex-shrink: 0;
	}
	.logo-img {
		max-width: 92px;
		max-height: 92px;
		object-fit: contain;
	}
</style>
