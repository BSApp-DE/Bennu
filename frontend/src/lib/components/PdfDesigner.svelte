<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
	import { _ } from 'svelte-i18n';
	import { Designer } from '@pdfme/ui';
	import { text, image, barcodes } from '@pdfme/schemas';
	import type { Template } from '@pdfme/common';
	import { Button, Icon } from '@sveltestrap/sveltestrap';

	interface Props {
		template: Template;
		onSave: (template: Template) => void;
	}
	let { template, onSave }: Props = $props();

	let container = $state<HTMLDivElement | null>(null);
	let designer: Designer | null = null;

	onMount(() => {
		if (!container) return;
		designer = new Designer({
			domContainer: container,
			// $pdfme/ui calls structuredClone() internally, which fails on Svelte 5's
			// reactive $state proxy — pass a plain snapshot instead.
			template: $state.snapshot(template),
			plugins: { text, image, ...barcodes }
		});
	});

	onDestroy(() => {
		designer?.destroy();
		designer = null;
	});

	function handleSave() {
		if (designer) onSave(designer.getTemplate());
	}
</script>

<div class="pdf-designer">
	<div class="d-flex justify-content-end mb-2">
		<Button color="success" onclick={handleSave}>
			<Icon name="floppy" class="me-1" />{$_('druckvorlagen.speichern')}
		</Button>
	</div>
	<div bind:this={container} class="pdf-designer-container"></div>
</div>

<style>
	.pdf-designer-container {
		width: 100%;
		height: 75vh;
		border: 1px solid var(--bs-border-color);
		border-radius: 0.375rem;
	}
</style>
