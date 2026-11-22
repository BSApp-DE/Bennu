<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import { homepageApi } from '$lib/api/homepage';
	import { APIError } from '$lib/api/client';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import { Container, Spinner, Form, FormGroup, Label } from '@sveltestrap/sveltestrap';
	import FormField from '$lib/components/FormField.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import FormFooter from '$lib/components/FormFooter.svelte';
	import RichTextEditor from '$lib/components/RichTextEditor.svelte';

	const isNew = $derived($page.params.id === 'neu');
	const entryId = $derived(isNew ? null : Number($page.params.id));
	const isAdmin = $derived(!!auth.user?.is_staff);

	$effect(() => {
		if (auth.initialized && !isAdmin) goto('/verwaltung');
	});

	let titel = $state('');
	let text = $state('');
	let datum = $state('');

	let loading = $state(true);
	let saving = $state(false);

	const canSave = $derived(!!(titel.trim() && text && datum));

	function heute(): string {
		return new Date().toLocaleDateString('sv-SE');
	}

	// goto() zwischen zwei IDs (z. B. /neu → /5) mountet die Komponente nicht neu — daher
	// hier den gesamten Formular-State zurücksetzen, bevor geladen wird.
	async function loadData(id: number | null) {
		loading = true;
		titel = '';
		text = '';
		datum = heute();
		saving = false;
		if (id === null) {
			loading = false;
			return;
		}
		if (!Number.isInteger(id) || id < 1) {
			goto('/verwaltung/about');
			return;
		}
		try {
			const e = await homepageApi.getAboutEntry(auth.accessToken!, id);
			titel = e.title;
			text = e.text;
			datum = e.date;
		} catch (e) {
			if (e instanceof APIError && e.status === 404) {
				goto('/verwaltung/about');
				return;
			}
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	$effect(() => {
		const id = entryId;
		if (auth.initialized && isAdmin) loadData(id);
	});

	async function save(e: Event) {
		e.preventDefault();
		if (!canSave) {
			if (!text) toasts.error($_('aboutadmin.text_required'));
			return;
		}
		saving = true;
		try {
			const payload = { title: titel.trim(), text, date: datum };
			if (isNew) {
				await homepageApi.createAbout(auth.accessToken!, payload);
				toasts.success($_('aboutadmin.created'));
				goto('/verwaltung/about');
			} else {
				const updated = await homepageApi.updateAbout(auth.accessToken!, entryId!, payload);
				titel = updated.title;
				text = updated.text;
				datum = updated.date;
				toasts.success($_('aboutadmin.saved'));
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			saving = false;
		}
	}
</script>

<svelte:head>
	<title
		>{isNew ? $_('aboutadmin.create_title') : $_('aboutadmin.edit_title')} – BSApp - Bennu</title
	>
</svelte:head>

<Container class="py-4" xl>
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('aboutadmin.title'), href: '/verwaltung/about' },
			{ label: isNew ? $_('aboutadmin.create_title') : titel || '…' }
		]}
	/>
	<h1 class="h4 mb-4">
		{isNew ? $_('aboutadmin.create_title') : $_('aboutadmin.edit_title')}
	</h1>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<Form onsubmit={save}>
			<FormField
				id="titel"
				label={$_('aboutadmin.titel')}
				bind:value={titel}
				placeholder={$_('aboutadmin.titel_placeholder')}
				maxlength={150}
				required
				icon="clock-history"
			/>

			<FormGroup class="mb-3">
				<Label for="datum">{$_('aboutadmin.datum')}</Label>
				<input
					id="datum"
					type="date"
					class="form-control"
					style="max-width: 220px"
					bind:value={datum}
					required
				/>
				<div class="form-text">{$_('aboutadmin.datum_hint')}</div>
			</FormGroup>

			<FormGroup class="mb-4">
				<div class="form-label">{$_('aboutadmin.text')}</div>
				<RichTextEditor bind:value={text} links />
			</FormGroup>

			<FormFooter
				{saving}
				disabled={!canSave}
				cancelHref="/verwaltung/about"
				saveLabel={$_('vereine.save')}
				cancelLabel={$_('vereine.cancel')}
			/>
		</Form>
	{/if}
</Container>
