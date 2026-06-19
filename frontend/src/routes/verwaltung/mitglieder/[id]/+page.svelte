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
	import {
		Container,
		Card,
		CardBody,
		CardHeader,
		Form,
		FormGroup,
		Label,
		Input,
		Spinner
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
	let geburtsdatum = $state('');
	let nationalitaet = $state('DE');
	let mitgliedsnummerSuffix = $state('');
	let vereinId = $state<number | null>(null);
	let beitrittsdatum = $state('');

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
				geburtsdatum = m.geburtsdatum;
				nationalitaet = m.nationalitaet;
				vereinId = m.verein_id;
				// Mitgliedsnummer in Prefix (Vereinsidentifier) + Suffix (eigene Nummer) aufteilen
				const prefix = vereine.find((v) => v.id === m.verein_id)?.identifier ?? '';
				mitgliedsnummerSuffix = m.mitgliedsnummer.startsWith(prefix) ? m.mitgliedsnummer.slice(prefix.length) : m.mitgliedsnummer;
				beitrittsdatum = m.beitrittsdatum;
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
				geburtsdatum,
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
		!!vorname && !!nachname && !!geburtsdatum && !!nationalitaet &&
		!!mitgliedsnummerSuffix && !!vereinId && !!beitrittsdatum
	);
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
						bind:geburtsdatum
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
</Container>
