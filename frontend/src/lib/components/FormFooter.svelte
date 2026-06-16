<script lang="ts">
	import { Button, Icon, Spinner } from '@sveltestrap/sveltestrap';

	interface Props {
		saving: boolean;
		disabled?: boolean;
		cancelHref: string;
		saveLabel: string;
		savingLabel?: string;
		cancelLabel: string;
	}
	let { saving, disabled = false, cancelHref, saveLabel, savingLabel, cancelLabel }: Props =
		$props();
</script>

<div class="d-flex gap-2 mt-3">
	<Button type="submit" color="success" disabled={disabled || saving}>
		{#if saving}
			<Spinner size="sm" class="me-1" />{savingLabel ?? saveLabel}
		{:else}
			<Icon name="check-lg" class="me-1" />{saveLabel}
		{/if}
	</Button>
	<Button color="outline-secondary" href={cancelHref}>
		{cancelLabel}
	</Button>
</div>
