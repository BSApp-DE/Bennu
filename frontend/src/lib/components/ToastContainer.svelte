<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { toasts } from '$lib/stores/toast.svelte';
	import { Icon, Tooltip } from '@sveltestrap/sveltestrap';

	const iconMap: Record<string, string> = {
		success: 'check-circle-fill',
		danger: 'exclamation-triangle-fill',
		warning: 'exclamation-circle-fill',
		info: 'info-circle-fill'
	};
</script>

<div class="toast-container position-fixed bottom-0 end-0 p-3" style="z-index: 1090">
	{#each toasts.list as toast (toast.id)}
		<div
			class="toast show align-items-center text-bg-{toast.type} border-0 mb-2"
			role="alert"
			aria-live="assertive"
		>
			<div class="d-flex">
				<div class="toast-body d-flex align-items-start gap-2">
					<Icon name={iconMap[toast.type] ?? 'info-circle-fill'} class="flex-shrink-0 mt-1" />
					<span>{toast.message}</span>
				</div>
				<button
					id="toast-close-{toast.id}"
					type="button"
					class="btn-close btn-close-white me-2 m-auto"
					aria-label={$_('common.close')}
					onclick={() => toasts.dismiss(toast.id)}
				></button>
				<Tooltip target="toast-close-{toast.id}" delay={500}>{$_('common.close')}</Tooltip>
			</div>
		</div>
	{/each}
</div>
