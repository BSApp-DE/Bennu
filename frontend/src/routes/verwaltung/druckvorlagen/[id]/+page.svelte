<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import { druckvorlagenApi, type DokumentTyp, type Sichtbarkeit } from '$lib/api/druckvorlagen';
	import { BLANK_PDF, type Template } from '@pdfme/common';
	import PdfDesigner from '$lib/components/PdfDesigner.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import { toastFromError, toasts } from '$lib/stores/toast.svelte';
	import {
		Container,
		Spinner,
		Form,
		FormGroup,
		Label,
		Input,
		Alert,
		Button,
		Icon
	} from '@sveltestrap/sveltestrap';
	import FormField from '$lib/components/FormField.svelte';

	const isNew = $derived($page.params.id === 'neu');
	const vorlageId = $derived(isNew ? null : Number($page.params.id));
	const dokumentTypAusQuery = $derived($page.url.searchParams.get('typ') as DokumentTyp | null);

	const canEdit = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission(isNew ? 'wettkampf.add_druckvorlage' : 'wettkampf.change_druckvorlage')
		)
	);

	$effect(() => {
		if (auth.initialized && !canEdit) goto('/verwaltung/druckvorlagen');
	});

	let name = $state('');
	let dokumentTyp = $state<DokumentTyp>('rueckennummern');
	let sichtbarkeit = $state<Sichtbarkeit>('privat');
	let templateJson = $state<Template>(
		JSON.parse(JSON.stringify({ basePdf: BLANK_PDF, schemas: [[]] }))
	);
	let istStandard = $state(false);

	let loading = $state(true);
	let loaded = $state(false);
	let saving = $state(false);

	onMount(async () => {
		if (isNew) {
			if (dokumentTypAusQuery) dokumentTyp = dokumentTypAusQuery;
			loading = false;
			return;
		}
		if (!auth.initialized) return;
		await load();
	});

	$effect(() => {
		if (!isNew && auth.initialized && vorlageId && !loaded) load();
	});

	async function load() {
		if (!vorlageId) return;
		loading = true;
		try {
			const v = await druckvorlagenApi.get(auth.accessToken!, vorlageId);
			name = v.name;
			dokumentTyp = v.document_type;
			sichtbarkeit = v.visibility;
			templateJson = v.template_json as unknown as Template;
			istStandard = v.is_default;
			loaded = true;
		} catch (e) {
			toastFromError(e);
			goto('/verwaltung/druckvorlagen');
		} finally {
			loading = false;
		}
	}

	async function handleDesignerSave(template: Template) {
		if (!name.trim()) {
			toasts.error($_('druckvorlagen.name_erforderlich'));
			return;
		}
		templateJson = template;
		saving = true;
		try {
			if (isNew) {
				const created = await druckvorlagenApi.create(auth.accessToken!, {
					name,
					document_type: dokumentTyp,
					visibility: sichtbarkeit,
					template_json: template as unknown as Record<string, unknown>
				});
				toasts.success($_('druckvorlagen.gespeichert'));
				goto(`/verwaltung/druckvorlagen/${created.id}`);
			} else if (vorlageId) {
				await druckvorlagenApi.update(auth.accessToken!, vorlageId, {
					name,
					visibility: sichtbarkeit,
					template_json: template as unknown as Record<string, unknown>
				});
				toasts.success($_('druckvorlagen.gespeichert'));
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			saving = false;
		}
	}

	async function duplizieren() {
		if (!vorlageId) return;
		try {
			const kopie = await druckvorlagenApi.duplizieren(auth.accessToken!, vorlageId);
			goto(`/verwaltung/druckvorlagen/${kopie.id}`);
		} catch (e) {
			toastFromError(e);
		}
	}
</script>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('druckvorlagen.title'), href: '/verwaltung/druckvorlagen' },
			{ label: isNew ? $_('druckvorlagen.create_title') : $_('druckvorlagen.edit_title') }
		]}
	/>
	<h1 class="h3 mb-3">
		{isNew ? $_('druckvorlagen.create_title') : $_('druckvorlagen.edit_title')}
	</h1>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if istStandard}
		<Alert color="warning">{$_('druckvorlagen.standard_hinweis')}</Alert>
		<Button color="primary" onclick={duplizieren}>
			<Icon name="files" class="me-1" />{$_('druckvorlagen.duplizieren')}
		</Button>
	{:else}
		<Form class="mb-3">
			<div class="row g-3">
				<div class="col-md-6">
					<FormField
						id="druckvorlage-name"
						label={$_('druckvorlagen.name')}
						bind:value={name}
						required
					/>
				</div>
				{#if isNew}
					<div class="col-md-3">
						<FormGroup>
							<Label for="druckvorlage-typ">{$_('druckvorlagen.dokument_typ')}</Label>
							<Input id="druckvorlage-typ" type="select" bind:value={dokumentTyp}>
								<option value="rueckennummern">{$_('druckvorlagen.typ_rueckennummern')}</option>
								<option value="lizenzen">{$_('druckvorlagen.typ_lizenzen')}</option>
								<option value="setzliste">{$_('druckvorlagen.typ_setzliste')}</option>
								<option value="bogenkontrollliste"
									>{$_('druckvorlagen.typ_bogenkontrollliste')}</option
								>
								<option value="meldezettel">{$_('druckvorlagen.typ_meldezettel')}</option>
								<option value="ergebnisliste">{$_('druckvorlagen.typ_ergebnisliste')}</option>
								<option value="schusszettel">{$_('druckvorlagen.typ_schusszettel')}</option>
								<option value="urkunde">{$_('druckvorlagen.typ_urkunde')}</option>
								<option value="mannschaftsschild"
									>{$_('druckvorlagen.typ_mannschaftsschild')}</option
								>
								<option value="abrechnung">{$_('druckvorlagen.typ_abrechnung')}</option>
								<option value="aushang">{$_('druckvorlagen.typ_aushang')}</option>
							</Input>
						</FormGroup>
					</div>
				{/if}
				<div class="col-md-3">
					<FormGroup>
						<Label for="druckvorlage-sichtbarkeit">{$_('druckvorlagen.sichtbarkeit')}</Label>
						<Input id="druckvorlage-sichtbarkeit" type="select" bind:value={sichtbarkeit}>
							<option value="privat">{$_('druckvorlagen.sichtbarkeit_privat')}</option>
							<option value="oeffentlich">{$_('druckvorlagen.sichtbarkeit_oeffentlich')}</option>
						</Input>
					</FormGroup>
				</div>
			</div>
		</Form>

		{#if !name.trim()}
			<Alert color="warning" class="mb-3">{$_('druckvorlagen.name_erforderlich')}</Alert>
		{/if}
		<PdfDesigner template={templateJson} {dokumentTyp} onSave={handleDesignerSave} />

		<div class="d-flex align-items-center gap-2 mt-3">
			{#if saving}<Spinner size="sm" />{/if}
			<Button color="outline-secondary" href="/verwaltung/druckvorlagen">
				{$_('druckvorlagen.back')}
			</Button>
		</div>
	{/if}
</Container>
