<script lang="ts">
	import DOMPurify from 'dompurify';

	interface Props {
		title?: string;
		content?: string;
		titelbildUrl?: string | null;
	}
	let { title = '', content = '', titelbildUrl = null }: Props = $props();
</script>

<div class:textblock-layout={!!titelbildUrl} class:rich-content={!titelbildUrl}>
	{#if title}
		<h3 class="h5 mb-3 textblock-title">{title}</h3>
	{/if}
	{#if titelbildUrl}
		<img src={titelbildUrl} alt="" class="textblock-image" />
	{/if}
	<div class:rich-content={!!titelbildUrl} class:textblock-content={!!titelbildUrl}>
		{@html DOMPurify.sanitize(content)}
	</div>
</div>

<style>
	:global(.rich-content p:last-child) {
		margin-bottom: 0;
	}

	/* Bootstrap-Utilities können ein "Bild spannt Titel+Text" Layout, das auf kleinen
	   Bildschirmen zwischen Titel und Text rutscht, nicht abbilden — daher CSS Grid mit
	   benannten Bereichen statt Flex/Order-Klassen. */
	.textblock-layout {
		display: grid;
		grid-template-areas: 'title' 'image' 'content';
		grid-template-columns: 1fr;
		gap: 1rem;
	}
	.textblock-title {
		grid-area: title;
	}
	.textblock-image {
		grid-area: image;
		width: 100%;
		max-height: 220px;
		object-fit: cover;
		border-radius: 0.375rem;
	}
	.textblock-content {
		grid-area: content;
	}

	@media (min-width: 768px) {
		.textblock-layout {
			grid-template-areas: 'image title' 'image content';
			grid-template-columns: 260px 1fr;
			column-gap: 1.5rem;
			align-items: start;
		}
		.textblock-image {
			max-height: none;
			height: 100%;
			max-width: 260px;
		}
	}
</style>
