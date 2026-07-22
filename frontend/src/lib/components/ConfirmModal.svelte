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
		/** Optionale zweite Aktion zwischen Abbrechen und Confirm (z.B. eine weniger
		 * destruktive Alternative). Wird nur gerendert, wenn onSecondary gesetzt ist. */
		secondaryLabel?: string;
		secondaryColor?: string;
		secondaryIcon?: string;
		onSecondary?: () => void;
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
		secondaryLabel = '',
		secondaryColor = 'primary',
		secondaryIcon = 'arrow-repeat',
		onSecondary,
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
		{#if onSecondary}
			<Button color={secondaryColor} disabled={loading} onclick={onSecondary}>
				<Icon name={secondaryIcon} class="me-1" />{secondaryLabel}
			</Button>
		{/if}
		<Button color={confirmColor} disabled={loading} onclick={onConfirm}>
			{#if loading}<Spinner size="sm" class="me-1" />{/if}
			<Icon name="trash" class="me-1" />{confirmLabel}
		</Button>
	</ModalFooter>
</Modal>
