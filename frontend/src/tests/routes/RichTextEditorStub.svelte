<script lang="ts">
	let { value = $bindable('') } = $props();
</script>

<textarea aria-label="Text" bind:value></textarea>
