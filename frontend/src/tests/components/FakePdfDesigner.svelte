<script lang="ts">
	interface Props {
		template: Record<string, unknown>;
		onSave: (template: Record<string, unknown>) => void;
	}
	let { template, onSave }: Props = $props();
</script>

<button type="button" onclick={() => onSave(template)}>Speichern (fake)</button>
