<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { Icon, Spinner } from '@sveltestrap/sveltestrap';
	import { attachPullToRefresh, PULL_THRESHOLD } from '$lib/utils/pullToRefresh';

	let distance = $state(0);
	let ready = $state(false);
	let refreshing = $state(false);

	onMount(() =>
		attachPullToRefresh({
			onProgress: (d, r) => {
				if (refreshing) return;
				distance = d;
				ready = r;
			},
			onRefresh: () => {
				refreshing = true;
				distance = PULL_THRESHOLD * 0.5;
				location.reload();
			}
		})
	);
</script>

{#if distance > 0 || refreshing}
	<div
		class="ptr position-fixed start-50 translate-middle-x rounded-circle bg-body shadow border d-flex align-items-center justify-content-center"
		style="top: calc(env(safe-area-inset-top, 0px) + {Math.max(distance - 36, 4)}px)"
		role="status"
		aria-live="polite"
		aria-label={refreshing ? $_('ptr.aktualisiere') : $_('ptr.ziehen')}
	>
		{#if refreshing}
			<Spinner size="sm" />
		{:else}
			<Icon
				name="arrow-clockwise"
				style="transform: rotate({Math.min(distance / (PULL_THRESHOLD * 0.5), 1) *
					(ready ? 360 : 270)}deg); transition: transform 0.1s;"
			/>
		{/if}
	</div>
{/if}

<style>
	.ptr {
		width: 36px;
		height: 36px;
		z-index: 2000;
		pointer-events: none;
	}
</style>
