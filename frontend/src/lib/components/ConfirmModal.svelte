<script lang="ts">
	import {
		Modal,
		ModalHeader,
		ModalBody,
		ModalFooter,
		Button,
		Spinner,
		Icon
	} from '@sveltestrap/sveltestrap';

	interface Props {
		open?: boolean;
		title?: string;
		message?: string;
		confirmLabel?: string;
		confirmColor?: string;
		loading?: boolean;
		onConfirm: () => void;
		onCancel: () => void;
	}

	let {
		open = false,
		title = 'Bestätigen',
		message = '',
		confirmLabel = 'Löschen',
		confirmColor = 'danger',
		loading = false,
		onConfirm,
		onCancel
	}: Props = $props();
</script>

<Modal isOpen={open} toggle={onCancel}>
	<ModalHeader toggle={onCancel}>{title}</ModalHeader>
	<ModalBody>
		<p class="mb-0">{message}</p>
	</ModalBody>
	<ModalFooter>
		<Button color="secondary" disabled={loading} onclick={onCancel}>
			<Icon name="x-lg" class="me-1" />Abbrechen
		</Button>
		<Button color={confirmColor} disabled={loading} onclick={onConfirm}>
			{#if loading}<Spinner size="sm" class="me-1" />{/if}
			<Icon name="trash" class="me-1" />{confirmLabel}
		</Button>
	</ModalFooter>
</Modal>
