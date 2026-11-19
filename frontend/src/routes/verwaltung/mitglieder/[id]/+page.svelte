<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import { vereineApi, type Verein } from '$lib/api/vereinsverwaltung';
	import { APIError } from '$lib/api/client';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import FormFooter from '$lib/components/FormFooter.svelte';
	import MitgliedFormFields from '$lib/components/MitgliedFormFields.svelte';
	import { istGueltigesGeburtsjahr } from '$lib/utils/geburtsjahr';
	import RichTextEditor from '$lib/components/RichTextEditor.svelte';
	import {
		Container,
		Card,
		CardBody,
		CardHeader,
		Form,
		FormGroup,
		Label,
		Input,
		Spinner,
		Button,
		Icon,
		Alert
	} from '@sveltestrap/sveltestrap';

	const routeId = $derived($page.params.id);
	const isNew = $derived(routeId === 'neu');

	const canWrite = $derived(
		isNew
			? !!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.add_vereinsmitglied'))
			: !!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.change_vereinsmitglied'))
	);

	$effect(() => {
		if (auth.initialized && !canWrite) goto('/verwaltung/mitglieder');
	});

	// form fields
	let vorname = $state('');
	let nachname = $state('');
	let geburtsjahr = $state<number | null>(null);
	let nationalitaet = $state('DE');
	let mitgliedsnummerSuffix = $state('');
	let vereinId = $state<number | null>(null);
	let beitrittsdatum = $state('');

	// Bio + Foto (nur für bestehende Mitglieder)
	let bio = $state('');
	let savingBio = $state(false);
	let fotoUrl = $state<string | null>(null);
	let uploadingFoto = $state(false);
	let deletingFoto = $state(false);
	let fotoFileInput = $state<HTMLInputElement | null>(null);

	let vereine = $state<Verein[]>([]);
	let loading = $state(true);
	let saving = $state(false);

	// DSGVO-Status (Issue #92/#94): Schritt 1 = per Löschen anonymisiert (Name bleibt),
	// Schritt 2 = vollständig anonymisiert (Name überschrieben). Ab Schritt 1 sperrt das Backend
	// jede Bearbeitung (409) — die Seite zeigt solche Mitglieder deshalb nur noch lesend.
	let dsgvoGeloescht = $state(false);
	let vollstaendigAnonymisiert = $state(false);
	let showAnonymisierenConfirm = $state(false);
	let anonymisierenLaeuft = $state(false);
	const canAnonymisieren = $derived(
		!isNew &&
			dsgvoGeloescht &&
			!vollstaendigAnonymisiert &&
			!!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.delete_vereinsmitglied'))
	);

	// Vereins-Identifier als Prefix — wird live aus dem ausgewählten Verein abgeleitet
	const mitgliedsnummerPrefix = $derived(vereine.find((v) => v.id === vereinId)?.identifier ?? '');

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
		dsgvoGeloescht = false;
		vollstaendigAnonymisiert = false;
		showAnonymisierenConfirm = false;
		try {
			vereine = await vereineApi.listVereine(auth.accessToken!);
			if (!isNew) {
				const m = await vereineApi.getMitglied(auth.accessToken!, Number(routeId));
				vorname = m.first_name;
				nachname = m.last_name;
				geburtsjahr = m.birth_year;
				nationalitaet = m.nationality;
				vereinId = m.club_id;
				// Mitgliedsnummer in Prefix (Vereinsidentifier) + Suffix (eigene Nummer) aufteilen
				const prefix = vereine.find((v) => v.id === m.club_id)?.identifier ?? '';
				mitgliedsnummerSuffix = m.member_number.startsWith(prefix)
					? m.member_number.slice(prefix.length)
					: m.member_number;
				beitrittsdatum = m.joined_on;
				bio = m.bio;
				fotoUrl = m.photo_url;
				dsgvoGeloescht = m.gdpr_deleted_at != null;
				vollstaendigAnonymisiert = m.fully_anonymized_at != null;
			} else {
				vereinId = vereine[0]?.id ?? null;
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	async function save() {
		if (!vereinId) return;
		saving = true;
		try {
			const data = {
				first_name: vorname,
				last_name: nachname,
				birth_year: geburtsjahr as number,
				nationality: nationalitaet,
				member_number: mitgliedsnummerPrefix + mitgliedsnummerSuffix,
				club_id: vereinId,
				joined_on: beitrittsdatum
			};
			if (isNew) {
				await vereineApi.createMitglied(auth.accessToken!, data);
			} else {
				await vereineApi.updateMitglied(auth.accessToken!, Number(routeId), data);
			}
			goto('/verwaltung/mitglieder');
		} catch (e) {
			if (e instanceof APIError && e.status === 409) {
				toasts.error($_('mitglieder.error_duplicate'));
			} else {
				toastFromError(e);
			}
		} finally {
			saving = false;
		}
	}

	const canSave = $derived(
		!dsgvoGeloescht &&
			!!vorname &&
			!!nachname &&
			istGueltigesGeburtsjahr(geburtsjahr) &&
			!!nationalitaet &&
			!!mitgliedsnummerSuffix &&
			!!vereinId &&
			!!beitrittsdatum
	);

	async function anonymisieren() {
		anonymisierenLaeuft = true;
		try {
			await vereineApi.anonymisiereMitglied(auth.accessToken!, Number(routeId));
			toasts.success($_('mitglieder.anonymisieren_success'));
			await loadData();
		} catch (e) {
			// 403 (keine Berechtigung) und 409 (Voraussetzung fehlt) tragen die Backend-Meldung
			showAnonymisierenConfirm = false;
			toastFromError(e);
		} finally {
			anonymisierenLaeuft = false;
		}
	}

	async function saveBio() {
		savingBio = true;
		try {
			await vereineApi.updateMitglied(auth.accessToken!, Number(routeId), { bio });
			toasts.success($_('mitglieder.bio_saved'));
		} catch (e) {
			toastFromError(e);
		} finally {
			savingBio = false;
		}
	}

	async function onFotoSelected(e: Event) {
		const file = (e.target as HTMLInputElement).files?.[0];
		if (!file) return;
		const allowed = ['image/jpeg', 'image/png', 'image/webp'];
		if (!allowed.includes(file.type)) {
			toasts.error($_('mitglieder.foto_error_type'));
			if (fotoFileInput) fotoFileInput.value = '';
			return;
		}
		if (file.size > 2 * 1024 * 1024) {
			toasts.error($_('mitglieder.foto_error_size'));
			if (fotoFileInput) fotoFileInput.value = '';
			return;
		}
		uploadingFoto = true;
		try {
			const updated = await vereineApi.uploadMitgliedFoto(auth.accessToken!, Number(routeId), file);
			fotoUrl = updated.photo_url;
		} catch (e) {
			toastFromError(e);
		} finally {
			uploadingFoto = false;
			if (fotoFileInput) fotoFileInput.value = '';
		}
	}

	async function removeFoto() {
		deletingFoto = true;
		try {
			await vereineApi.deleteMitgliedFoto(auth.accessToken!, Number(routeId));
			fotoUrl = null;
		} catch (e) {
			toastFromError(e);
		} finally {
			deletingFoto = false;
		}
	}
</script>

<Container class="py-4" xl>
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('mitglieder.title'), href: '/verwaltung/mitglieder' },
			{
				label: isNew
					? $_('mitglieder.create_title')
					: vorname || nachname
						? `${vorname} ${nachname}`.trim()
						: '…'
			}
		]}
	/>

	<Card>
		<CardHeader>
			<h5 class="mb-0">
				{isNew ? $_('mitglieder.create_title') : $_('mitglieder.edit_title')}
			</h5>
		</CardHeader>
		<CardBody>
			{#if loading}
				<div class="text-center py-4">
					<Spinner />
				</div>
			{:else}
				{#if vollstaendigAnonymisiert}
					<Alert color="secondary" id="hinweis-vollstaendig-anonymisiert">
						<Icon name="person-x" class="me-1" />{$_('mitglieder.anonymisiert_hinweis')}
					</Alert>
				{:else if dsgvoGeloescht}
					<Alert color="warning" id="hinweis-dsgvo-geloescht">
						<p class="mb-2">
							<Icon name="exclamation-triangle" class="me-1" />{$_(
								'mitglieder.dsgvo_geloescht_hinweis'
							)}
						</p>
						{#if canAnonymisieren}
							<Button
								id="anonymisieren-mitglied"
								color="danger"
								size="sm"
								onclick={() => (showAnonymisierenConfirm = true)}
							>
								<Icon name="person-x" class="me-1" />{$_('mitglieder.anonymisieren')}
							</Button>
						{/if}
					</Alert>
				{/if}
				<Form
					onsubmit={(e) => {
						e.preventDefault();
						save();
					}}
				>
					<!-- Ab dem ersten DSGVO-Schritt sperrt das Backend die Bearbeitung (409): Felder nur lesend -->
					<fieldset disabled={dsgvoGeloescht} class="border-0 p-0 m-0" style="min-width: 0">
						<MitgliedFormFields
							bind:vorname
							bind:nachname
							bind:geburtsjahr
							bind:nationalitaet
							bind:mitgliedsnummerSuffix
							bind:beitrittsdatum
							{mitgliedsnummerPrefix}
						/>

						<FormGroup>
							<Label for="verein">{$_('mitglieder.verein')} *</Label>
							<Input id="verein" type="select" bind:value={vereinId} required>
								{#each vereine as v (v.id)}
									<option value={v.id}>{v.name}</option>
								{/each}
							</Input>
						</FormGroup>
					</fieldset>

					<FormFooter
						{saving}
						disabled={!canSave}
						cancelHref="/verwaltung/mitglieder"
						saveLabel={$_('mitglieder.save')}
						savingLabel={$_('mitglieder.saving')}
						cancelLabel={$_('mitglieder.cancel')}
					/>
				</Form>
			{/if}
		</CardBody>
	</Card>

	{#if !isNew && !loading && !dsgvoGeloescht}
		<!-- Bio -->
		<Card class="mt-4 shadow-sm border-0">
			<CardHeader class="bg-transparent fw-semibold">
				<Icon name="text-left" class="me-1" />{$_('mitglieder.bio')}
			</CardHeader>
			<CardBody>
				<div class="mb-3">
					<RichTextEditor bind:value={bio} />
				</div>
				<Button color="primary" onclick={saveBio} disabled={savingBio}>
					{#if savingBio}
						<Spinner size="sm" class="me-1" />{$_('mitglieder.bio_saving')}
					{:else}
						<Icon name="floppy" class="me-1" />{$_('mitglieder.bio_save')}
					{/if}
				</Button>
			</CardBody>
		</Card>

		<!-- Foto -->
		<Card class="mt-4 shadow-sm border-0">
			<CardHeader class="bg-transparent fw-semibold">
				<Icon name="image" class="me-1" />{$_('mitglieder.foto_title')}
			</CardHeader>
			<CardBody>
				<div class="d-flex align-items-center gap-4 flex-wrap">
					<div
						class="border rounded-circle d-flex align-items-center justify-content-center bg-body-tertiary overflow-hidden flex-shrink-0"
						style="width:100px;height:100px;"
					>
						{#if fotoUrl}
							<img src={fotoUrl} alt="" class="w-100 h-100" style="object-fit:cover;" />
						{:else}
							<Icon name="person-circle" class="text-secondary" style="font-size:3.5rem;" />
						{/if}
					</div>
					<div class="d-flex flex-column gap-2">
						<input
							bind:this={fotoFileInput}
							type="file"
							accept="image/jpeg,image/png,image/webp"
							class="d-none"
							onchange={onFotoSelected}
						/>
						<Button
							color="primary"
							size="sm"
							onclick={() => fotoFileInput?.click()}
							disabled={uploadingFoto}
						>
							{#if uploadingFoto}
								<Spinner size="sm" class="me-1" />
							{:else}
								<Icon name="upload" class="me-1" />
							{/if}
							{$_('mitglieder.foto_upload')}
						</Button>
						{#if fotoUrl}
							<Button color="danger" size="sm" onclick={removeFoto} disabled={deletingFoto}>
								{#if deletingFoto}
									<Spinner size="sm" class="me-1" />
								{:else}
									<Icon name="trash" class="me-1" />
								{/if}
								{$_('mitglieder.foto_delete')}
							</Button>
						{/if}
						<small class="text-muted">{$_('mitglieder.foto_hint')}</small>
					</div>
				</div>
			</CardBody>
		</Card>
	{/if}
	<ConfirmModal
		open={showAnonymisierenConfirm}
		title={$_('mitglieder.anonymisieren_title')}
		message={$_('mitglieder.anonymisieren_confirm', {
			values: { name: `${vorname} ${nachname}`.trim() }
		})}
		confirmLabel={$_('mitglieder.anonymisieren_confirm_button')}
		confirmColor="danger"
		confirmIcon="person-x"
		loading={anonymisierenLaeuft}
		onConfirm={anonymisieren}
		onCancel={() => (showAnonymisierenConfirm = false)}
	/>
</Container>
