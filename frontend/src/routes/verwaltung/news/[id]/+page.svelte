<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import { homepageApi } from '$lib/api/homepage';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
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

	const ALLOWED_IMAGE_TYPES = [
		'image/jpeg',
		'image/png',
		'image/webp',
		'image/svg+xml',
		'image/gif'
	];
	const MAX_IMAGE_SIZE = 2 * 1024 * 1024;

	const isNew = $derived($page.params.id === 'neu');
	const newsId = $derived(isNew ? null : Number($page.params.id));
	const isAdmin = $derived(!!auth.user?.is_staff);

	$effect(() => {
		if (auth.initialized && !isAdmin) goto('/verwaltung');
	});

	let titel = $state('');
	let text = $state('');
	let veroeffentlichtAm = $state('');
	let bildUrl = $state<string | null>(null);

	let loading = $state(true);
	let saving = $state(false);
	let uploadingBild = $state(false);
	let deletingBild = $state(false);
	let fileInput = $state<HTMLInputElement | null>(null);

	const canSave = $derived(!!(titel.trim() && text && veroeffentlichtAm));

	function heute(): string {
		return new Date().toLocaleDateString('sv-SE');
	}

	// goto() zwischen zwei IDs (z. B. /neu → /5) mountet die Komponente nicht neu — daher
	// hier den gesamten Formular-State zurücksetzen, bevor geladen wird.
	async function loadData(id: number | null) {
		loading = true;
		titel = '';
		text = '';
		veroeffentlichtAm = heute();
		bildUrl = null;
		saving = false;
		uploadingBild = false;
		deletingBild = false;
		if (id === null) {
			loading = false;
			return;
		}
		try {
			const alle = await homepageApi.getNewsVerwaltung(auth.accessToken!);
			const b = alle.find((x) => x.id === id);
			if (!b) {
				goto('/verwaltung/news');
				return;
			}
			titel = b.titel;
			text = b.text;
			veroeffentlichtAm = b.veroeffentlicht_am;
			bildUrl = b.bild_url;
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	$effect(() => {
		const id = newsId;
		if (auth.initialized && isAdmin) loadData(id);
	});

	async function save(e: Event) {
		e.preventDefault();
		if (!canSave) {
			if (!text) toasts.error($_('newsadmin.text_required'));
			return;
		}
		saving = true;
		try {
			const payload = { titel: titel.trim(), text, veroeffentlicht_am: veroeffentlichtAm };
			if (isNew) {
				await homepageApi.createNews(auth.accessToken!, payload);
				toasts.success($_('newsadmin.created'));
				goto('/verwaltung/news');
			} else {
				const updated = await homepageApi.updateNews(auth.accessToken!, newsId!, payload);
				titel = updated.titel;
				text = updated.text;
				veroeffentlichtAm = updated.veroeffentlicht_am;
				toasts.success($_('newsadmin.saved'));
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
		if (!file || !newsId) return;
		if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
			toasts.error($_('newsadmin.bild_error_type'));
			input.value = '';
			return;
		}
		if (file.size > MAX_IMAGE_SIZE) {
			toasts.error($_('newsadmin.bild_error_size'));
			input.value = '';
			return;
		}
		uploadingBild = true;
		try {
			const result = await homepageApi.uploadNewsBild(auth.accessToken!, newsId, file);
			bildUrl = result.bild_url;
		} catch (err) {
			toastFromError(err);
		} finally {
			uploadingBild = false;
			if (fileInput) fileInput.value = '';
		}
	}

	async function removeBild() {
		if (!newsId) return;
		deletingBild = true;
		try {
			await homepageApi.deleteNewsBild(auth.accessToken!, newsId);
			bildUrl = null;
		} catch (e) {
			toastFromError(e);
		} finally {
			deletingBild = false;
		}
	}
</script>

<svelte:head>
	<title>{isNew ? $_('newsadmin.create_title') : $_('newsadmin.edit_title')} – BSApp - Bennu</title>
</svelte:head>

<Container class="py-4" xl>
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('newsadmin.title'), href: '/verwaltung/news' },
			{ label: isNew ? $_('newsadmin.create_title') : titel || '…' }
		]}
	/>
	<h1 class="h4 mb-4">{isNew ? $_('newsadmin.create_title') : $_('newsadmin.edit_title')}</h1>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<Form onsubmit={save}>
			<FormField
				id="titel"
				label={$_('newsadmin.titel')}
				bind:value={titel}
				placeholder={$_('newsadmin.titel_placeholder')}
				maxlength={150}
				required
				icon="newspaper"
			/>

			<FormGroup class="mb-3">
				<Label for="veroeffentlicht_am">{$_('newsadmin.datum')}</Label>
				<input
					id="veroeffentlicht_am"
					type="date"
					class="form-control"
					style="max-width: 220px"
					bind:value={veroeffentlichtAm}
					required
				/>
				<div class="form-text">{$_('newsadmin.datum_hint')}</div>
			</FormGroup>

			<FormGroup class="mb-4">
				<div class="form-label">{$_('newsadmin.text')}</div>
				<RichTextEditor bind:value={text} />
			</FormGroup>

			<FormFooter
				{saving}
				disabled={!canSave}
				cancelHref="/verwaltung/news"
				saveLabel={$_('vereine.save')}
				cancelLabel={$_('vereine.cancel')}
			/>
		</Form>

		<div class="card border-0 shadow-sm mt-4">
			<div class="card-header bg-transparent fw-semibold">
				<Icon name="image" class="me-1" />{$_('newsadmin.bild_title')}
			</div>
			<div class="card-body">
				{#if isNew}
					<p class="text-muted small mb-0">{$_('newsadmin.bild_nach_speichern')}</p>
				{:else}
					<div class="d-flex align-items-center gap-4 flex-wrap">
						{#if bildUrl}
							<img
								src={bildUrl}
								alt={titel}
								id="news-bild-vorschau"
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
							<p class="text-muted small mb-2">{$_('newsadmin.bild_hint')}</p>
							<div class="d-flex gap-2 flex-wrap">
								<label class="btn btn-success btn-sm mb-0" class:disabled={uploadingBild}>
									{#if uploadingBild}
										<Spinner size="sm" class="me-1" />
									{:else}
										<Icon name="upload" class="me-1" />
									{/if}
									{$_('newsadmin.bild_upload')}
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
										{$_('newsadmin.bild_delete')}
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
