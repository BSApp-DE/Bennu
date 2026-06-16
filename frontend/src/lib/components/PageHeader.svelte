<script lang="ts">
	import { Button, Icon } from '@sveltestrap/sveltestrap';
	import type { Snippet } from 'svelte';

	interface Props {
		title: string;
		createHref?: string;
		createLabel?: string;
		actions?: Snippet;
	}
	let { title, createHref, createLabel, actions }: Props = $props();
</script>

<div class="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
	<h1 class="h3 mb-0">{title}</h1>
	<div class="d-flex gap-2 align-items-center">
		{#if actions}
			{@render actions()}
		{/if}
		{#if createHref && createLabel}
			<Button color="success" size="sm" href={createHref}>
				<Icon name="plus-lg" class="me-1" />{createLabel}
			</Button>
		{/if}
	</div>
</div>
