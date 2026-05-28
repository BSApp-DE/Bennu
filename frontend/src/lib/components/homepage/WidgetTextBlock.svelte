<script lang="ts">
	import DOMPurify from 'dompurify';

	interface Props {
		title?: string;
		content?: string;
	}
	let { title = '', content = '' }: Props = $props();
</script>

<div class="rich-content">
	{#if title}
		<h3 class="h5 mb-3">{title}</h3>
	{/if}
	{@html DOMPurify.sanitize(content)}
</div>

<style>
	:global(.rich-content p:last-child) {
		margin-bottom: 0;
	}
</style>
