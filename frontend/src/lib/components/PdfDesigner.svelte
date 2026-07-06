<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
	import { _ } from 'svelte-i18n';
	import { Designer } from '@pdfme/ui';
	import { text, image, barcodes, table, rectangle, line } from '@pdfme/schemas';
	import type { Template } from '@pdfme/common';
	import { Button, Icon, Modal, ModalHeader, ModalBody } from '@sveltestrap/sveltestrap';
	import type { DokumentTyp } from '$lib/api/druckvorlagen';
	import { PLACEHOLDER_CATALOG } from '$lib/pdf/placeholders';

	interface Props {
		template: Template;
		dokumentTyp: DokumentTyp;
		onSave: (template: Template) => void;
	}
	let { template, dokumentTyp, onSave }: Props = $props();

	let container = $state<HTMLDivElement | null>(null);
	let designer: Designer | null = null;
	let platzhalterOpen = $state(false);
	let copiedName = $state<string | null>(null);

	const placeholders = $derived(PLACEHOLDER_CATALOG[dokumentTyp] ?? []);

	onMount(() => {
		if (!container) return;
		designer = new Designer({
			domContainer: container,
			// $pdfme/ui calls structuredClone() internally, which fails on Svelte 5's
			// reactive $state proxy — pass a plain snapshot instead.
			template: $state.snapshot(template),
			plugins: { text, image, table, rectangle, line, ...barcodes }
		});
	});

	onDestroy(() => {
		designer?.destroy();
		designer = null;
	});

	function handleSave() {
		if (designer) onSave(designer.getTemplate());
	}

	async function copyPlaceholder(placeholder: (typeof placeholders)[number]) {
		const value = placeholder.kind === 'text' ? `{${placeholder.name}}` : placeholder.name;
		await navigator.clipboard.writeText(value);
		copiedName = placeholder.name;
		setTimeout(() => (copiedName = null), 1500);
	}
</script>

<div class="pdf-designer">
	<div class="d-flex justify-content-end gap-2 mb-2">
		<Button color="outline-secondary" onclick={() => (platzhalterOpen = true)}>
			<Icon name="braces" class="me-1" />{$_('druckvorlagen.platzhalter_button')}
		</Button>
		<Button color="success" onclick={handleSave}>
			<Icon name="floppy" class="me-1" />{$_('druckvorlagen.speichern')}
		</Button>
	</div>
	<div bind:this={container} class="pdf-designer-container"></div>
</div>

<Modal isOpen={platzhalterOpen} toggle={() => (platzhalterOpen = false)}>
	<ModalHeader toggle={() => (platzhalterOpen = false)}>
		{$_('druckvorlagen.platzhalter_modal_title')}
	</ModalHeader>
	<ModalBody>
		{#if placeholders.length === 0}
			<p class="text-muted mb-0">{$_('druckvorlagen.platzhalter_keine')}</p>
		{:else}
			<ul class="list-unstyled mb-0">
				{#each placeholders as placeholder (placeholder.name)}
					<li class="py-2 border-bottom">
						<div class="d-flex justify-content-between align-items-center">
							<div>
								<code>{placeholder.kind === 'text' ? `{${placeholder.name}}` : placeholder.name}</code>
								<span class="badge bg-secondary ms-1">
									{$_(`druckvorlagen.platzhalter_typ_${placeholder.kind}`)}
								</span>
								<div class="text-muted small">{placeholder.beschreibung}</div>
							</div>
							<Button
								color="outline-primary"
								size="sm"
								onclick={() => copyPlaceholder(placeholder)}
							>
								<Icon name={copiedName === placeholder.name ? 'check-lg' : 'clipboard'} />
							</Button>
						</div>
						<div class="text-muted small fst-italic mt-1">
							{$_(`druckvorlagen.platzhalter_hint_${placeholder.kind}`)}
						</div>
					</li>
				{/each}
			</ul>
		{/if}
	</ModalBody>
</Modal>

<style>
	.pdf-designer-container {
		width: 100%;
		height: 75vh;
		border: 1px solid var(--bs-border-color);
		border-radius: 0.375rem;
	}
</style>
