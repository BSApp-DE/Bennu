<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount, untrack } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import DOMPurify from 'dompurify';
	import { auth } from '$lib/stores/auth.svelte';
	import { nachrichtenApi, type NachrichtDetail } from '$lib/api/nachrichten';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
		Container,
		Card,
		CardBody,
		CardHeader,
		Form,
		Button,
		Spinner,
		Icon,
		Alert
	} from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import RichTextEditor from '$lib/components/RichTextEditor.svelte';

	const nachrichtId = $derived(Number($page.params.id));

	$effect(() => {
		if (auth.initialized && !auth.isAuthenticated) goto('/login');
	});

	let detail = $state<NachrichtDetail | null>(null);
	let loading = $state(true);
	let antwortText = $state('');
	let sending = $state(false);

	async function load() {
		loading = true;
		antwortText = '';
		try {
			const geladen = await nachrichtenApi.get(auth.accessToken!, nachrichtId);
			detail = geladen;
			if (geladen.empfaenger_id === auth.user?.id && !geladen.gelesen_am) {
				const aktualisiert = await nachrichtenApi.markiereGelesen(auth.accessToken!, nachrichtId);
				detail = { ...geladen, gelesen_am: aktualisiert.gelesen_am };
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	onMount(async () => {
		if (!auth.initialized) return;
		await load();
	});

	$effect(() => {
		// load() liest auth.accessToken vor dem ersten await — nicht tracken, sonst Endlosschleife
		// bei Token-Refresh (siehe CLAUDE.md, DruckModal-Konvention).
		void nachrichtId; // bewusste Abhängigkeit — beim Wechsel der Route neu laden
		if (auth.initialized && auth.isAuthenticated) untrack(() => load());
	});

	async function sendeAntwort(e: Event) {
		e.preventDefault();
		if (!detail || !antwortText.trim()) return;
		const wurzel = detail.thread[0] ?? detail;
		const gegenueber = wurzel.sender_id === auth.user?.id ? wurzel.empfaenger_id : wurzel.sender_id;
		if (!gegenueber) return;
		sending = true;
		try {
			await nachrichtenApi.create(auth.accessToken!, {
				empfaenger_id: gegenueber,
				betreff: `Re: ${wurzel.betreff}`,
				text: antwortText,
				parent_id: detail.id
			});
			toasts.success($_('nachrichten.gesendet_toast'));
			await load();
		} catch (e) {
			toastFromError(e);
		} finally {
			sending = false;
		}
	}
</script>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('nachrichten.title'), href: '/nachrichten' },
			{ label: detail?.betreff ?? '…' }
		]}
	/>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if detail}
		{#if detail.broadcast_anzahl > 0}
			<Alert color="info">
				<Icon name="megaphone" class="me-1" />
				{$_('nachrichten.broadcast_hinweis', { values: { anzahl: detail.broadcast_anzahl } })}
			</Alert>
		{/if}

		<Card class="mb-4 shadow-sm border-0">
			<CardBody>
				{#each detail.thread as nachricht, i (nachricht.id)}
					<div class="thread-item pb-4 mb-4 {i < detail.thread.length - 1 ? 'border-bottom' : ''}">
						<div class="d-flex justify-content-between align-items-start mb-2 flex-wrap gap-1">
							<div>
								<span class="fw-semibold">{nachricht.sender_username ?? '—'}</span>
								<Icon name="arrow-right" class="mx-1 text-muted small" />
								<span class="text-muted">{nachricht.empfaenger_username ?? '—'}</span>
							</div>
							<span class="text-muted small">
								{new Date(nachricht.erstellt_am).toLocaleString('de-DE')}
							</span>
						</div>
						<h6 class="mb-2">{nachricht.betreff}</h6>
						<div class="rich-content">{@html DOMPurify.sanitize(nachricht.text)}</div>
					</div>
				{/each}
			</CardBody>
		</Card>

		<Card class="shadow-sm border-0">
			<CardHeader class="bg-transparent fw-semibold">{$_('nachrichten.antworten')}</CardHeader>
			<CardBody>
				<Form onsubmit={sendeAntwort}>
					<RichTextEditor bind:value={antwortText} />
					<div class="mt-3">
						<Button type="submit" color="success" disabled={sending || !antwortText.trim()}>
							{#if sending}
								<Spinner size="sm" class="me-1" />
							{:else}
								<Icon name="send" class="me-1" />
							{/if}
							{$_('nachrichten.antwort_senden')}
						</Button>
					</div>
				</Form>
			</CardBody>
		</Card>
	{/if}
</Container>
