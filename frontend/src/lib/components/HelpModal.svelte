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
</script>

<Modal isOpen={open} toggle={onClose} size="lg">
	<ModalHeader toggle={onClose}>{$_('hilfe.titel')}</ModalHeader>
	<ModalBody>
		{#if slug}
			<DocArticle {slug} />
		{/if}
	</ModalBody>
	<ModalFooter>
		<a href={resolve('/hilfe')} onclick={onClose}>{$_('hilfe.zur_vollstaendigen_hilfe')}</a>
	</ModalFooter>
</Modal>
