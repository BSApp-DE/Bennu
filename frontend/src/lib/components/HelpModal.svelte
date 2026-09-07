<script lang="ts">
	import { Modal, ModalHeader, ModalBody, ModalFooter } from '@sveltestrap/sveltestrap';
	import { _ } from 'svelte-i18n';
	import { resolve } from '$app/paths';
	import DocArticle from '$lib/components/DocArticle.svelte';

	interface Props {
		open: boolean;
		slug: string | null;
		onClose: () => void;
	}

	let { open, slug, onClose }: Props = $props();

	// Klick auf einen Link innerhalb des Artikel-Inhalts (z.B. Querverweis auf einen
	// anderen Hilfe-Artikel) navigiert normal, ließe das Modal aber offen über der neuen
	// Seite hängen statt sie zu zeigen — Event-Delegation statt Handler pro Link, da der
	// Inhalt aus beliebigem Markdown kommt.
	function onBodyClick(e: MouseEvent) {
		if ((e.target as HTMLElement).closest('a')) onClose();
	}
</script>

<Modal isOpen={open} toggle={onClose} size="lg">
	<ModalHeader toggle={onClose}>{$_('hilfe.titel')}</ModalHeader>
	<ModalBody onclick={onBodyClick}>
		{#if slug}
			<DocArticle {slug} />
		{/if}
	</ModalBody>
	<ModalFooter>
		<a href={resolve('/hilfe')} onclick={onClose}>{$_('hilfe.zur_vollstaendigen_hilfe')}</a>
	</ModalFooter>
</Modal>
