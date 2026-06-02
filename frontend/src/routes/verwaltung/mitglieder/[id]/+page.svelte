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
	import { NATIONEN } from '$lib/i18n/nationen';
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
		Icon,
		FormText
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
	let kampfrichter = $state(false);
	let hasUser = $state(false); // ob Mitglied ein Benutzerkonto hat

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
				kampfrichter = m.kampfrichter;
				hasUser = m.user_id !== null;
			} else {
				vereinId = vereine[0]?.id ?? null;
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	// Mitgliedsnummer-Suffix: Leerzeichen beim Tippen entfernen (Geschäftsregel)
	function onMitgliedsnummerInput(e: Event) {
		const input = e.target as HTMLInputElement;
		mitgliedsnummerSuffix = input.value.replace(/\s/g, '');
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
				beitrittsdatum,
				kampfrichter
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

<Container class="py-4" style="max-width:700px">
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
					<div class="row g-3">
						<div class="col-md-6">
							<FormGroup>
								<Label for="vorname">{$_('mitglieder.vorname')} *</Label>
								<Input
									id="vorname"
									type="text"
									bind:value={vorname}
									placeholder={$_('mitglieder.vorname_placeholder')}
									required
									pattern="(?=.*[A-Za-zäÄüÜöÖß])[A-Za-zäÄüÜöÖß\-\ \(\)]{'{1,50}'}"
									maxlength={50}
								/>
							</FormGroup>
						</div>
						<div class="col-md-6">
							<FormGroup>
								<Label for="nachname">{$_('mitglieder.nachname')} *</Label>
								<Input
									id="nachname"
									type="text"
									bind:value={nachname}
									placeholder={$_('mitglieder.nachname_placeholder')}
									required
									pattern="(?=.*[A-Za-zäÄüÜöÖß])[A-Za-zäÄüÜöÖß\-\ \(\)]{'{1,50}'}"
									maxlength={50}
								/>
							</FormGroup>
						</div>
					</div>

					<div class="row g-3">
						<div class="col-md-6">
							<FormGroup>
								<Label for="geburtsdatum">{$_('mitglieder.geburtsdatum')} *</Label>
								<Input
									id="geburtsdatum"
									type="date"
									bind:value={geburtsdatum}
									required
								/>
							</FormGroup>
						</div>
						<div class="col-md-6">
							<FormGroup>
								<Label for="beitrittsdatum">{$_('mitglieder.beitrittsdatum')} *</Label>
								<Input
									id="beitrittsdatum"
									type="date"
									bind:value={beitrittsdatum}
									required
								/>
							</FormGroup>
						</div>
					</div>

					<FormGroup>
						<Label for="mitgliedsnummer">{$_('mitglieder.mitgliedsnummer')} *</Label>
						<div class="input-group">
							<span class="input-group-text font-monospace fw-semibold text-primary">
								{mitgliedsnummerPrefix || '…'}
							</span>
							<Input
								id="mitgliedsnummer"
								type="text"
								value={mitgliedsnummerSuffix}
								oninput={onMitgliedsnummerInput}
								placeholder={$_('mitglieder.mitgliedsnummer_placeholder')}
								required
								pattern="(?=.*[0-9])[A-Za-z0-9\-_]{'{1,50}'}"
								maxlength={50}
								style="font-family: monospace"
							/>
						</div>
						<FormText>Mind. eine Ziffer, alphanumerisch + - _, max 50 Zeichen. Leerzeichen werden automatisch entfernt.</FormText>
					</FormGroup>

					<div class="row g-3">
						<div class="col-md-6">
							<FormGroup>
								<Label for="nationalitaet">{$_('mitglieder.nationalitaet')} *</Label>
								<Input id="nationalitaet" type="select" bind:value={nationalitaet} required>
									{#each NATIONEN as n (n.code)}
										<option value={n.code}>{n.name} ({n.code})</option>
									{/each}
								</Input>
							</FormGroup>
						</div>
						<div class="col-md-6">
							<FormGroup>
								<Label for="verein">{$_('mitglieder.verein')} *</Label>
								<Input id="verein" type="select" bind:value={vereinId} required>
									{#each vereine as v (v.id)}
										<option value={v.id}>{v.name}</option>
									{/each}
								</Input>
							</FormGroup>
						</div>
					</div>

					<FormGroup>
						<div class="form-check">
							<Input
								id="kampfrichter"
								type="checkbox"
								class="form-check-input"
								bind:checked={kampfrichter}
								disabled={!hasUser && !isNew ? true : undefined}
							/>
							<Label for="kampfrichter" class="form-check-label">
								{$_('mitglieder.kampfrichter')}
							</Label>
						</div>
						{#if !hasUser && !isNew}
							<FormText class="text-warning">
								<Icon name="exclamation-triangle" class="me-1" />{$_('mitglieder.kampfrichter_hint')}
							</FormText>
						{/if}
					</FormGroup>

					<div class="d-flex gap-2 mt-3">
						<Button type="submit" color="success" disabled={saving || !canSave}>
							{#if saving}
								<Spinner size="sm" class="me-1" />{$_('mitglieder.saving')}
							{:else}
								<Icon name="check-lg" class="me-1" />{$_('mitglieder.save')}
							{/if}
						</Button>
						<Button color="outline-secondary" href="/verwaltung/mitglieder">
							{$_('mitglieder.cancel')}
						</Button>
					</div>
				</Form>
			{/if}
		</CardBody>
	</Card>
</Container>
