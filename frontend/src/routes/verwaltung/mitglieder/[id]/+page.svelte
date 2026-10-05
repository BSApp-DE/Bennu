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
		Icon
	} from '@sveltestrap/sveltestrap';

	const routeId = $derived($page.params.id);
	const isNew = $derived(routeId === 'neu');

	const canWrite = $derived(
		isNew
			? !!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.add_vereinsmitglied'))
			: !!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.change_vereinsmitglied'))
	);

	$effect(() => {
		if (auth.initialized && !canWrite) goto("/verwaltung/mitglieder");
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
		try {
			vereine = await vereineApi.listVereine(auth.accessToken!);
			if (!isNew) {
				const m = await vereineApi.getMitglied(auth.accessToken!, Number(routeId));
				vorname = m.vorname;
				nachname = m.nachname;
				geburtsjahr = m.geburtsjahr;
				nationalitaet = m.nationalitaet;
				vereinId = m.verein_id;
				// Mitgliedsnummer in Prefix (Vereinsidentifier) + Suffix (eigene Nummer) aufteilen
				const prefix = vereine.find((v) => v.id === m.verein_id)?.identifier ?? '';
				mitgliedsnummerSuffix = m.mitgliedsnummer.startsWith(prefix) ? m.mitgliedsnummer.slice(prefix.length) : m.mitgliedsnummer;
				beitrittsdatum = m.beitrittsdatum;
				bio = m.bio;
				fotoUrl = m.foto_url;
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
				vorname,
				nachname,
				geburtsjahr: geburtsjahr as number,
				nationalitaet,
				mitgliedsnummer: mitgliedsnummerPrefix + mitgliedsnummerSuffix,
				verein_id: vereinId,
				beitrittsdatum
			};
			if (isNew) {
				await vereineApi.createMitglied(auth.accessToken!, data);
			} else {
				await vereineApi.updateMitglied(auth.accessToken!, Number(routeId), data);
			}
			goto("/verwaltung/mitglieder");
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
		!!vorname && !!nachname && istGueltigesGeburtsjahr(geburtsjahr) && !!nationalitaet &&
		!!mitgliedsnummerSuffix && !!vereinId && !!beitrittsdatum
	);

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
			fotoUrl = updated.foto_url;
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
	<Breadcrumb items={[
		{ label: $_('verwaltung.title'), href: '/verwaltung' },
		{ label: $_('mitglieder.title'), href: '/verwaltung/mitglieder' },
		{ label: isNew ? $_('mitglieder.create_title') : (vorname || nachname ? `${vorname} ${nachname}`.trim() : '…') }
	]} />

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
				<Form onsubmit={(e) => { e.preventDefault(); save(); }}>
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

	{#if !isNew && !loading}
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
					<div class="border rounded-circle d-flex align-items-center justify-content-center bg-light overflow-hidden flex-shrink-0"
						style="width:100px;height:100px;">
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
						<Button color="primary" size="sm" onclick={() => fotoFileInput?.click()} disabled={uploadingFoto}>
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
</Container>
