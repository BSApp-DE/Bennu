<script lang="ts">
	import { _ } from 'svelte-i18n';
	import {
		Button,
		Icon,
		Modal,
		ModalHeader,
		ModalBody,
		ModalFooter
	} from '@sveltestrap/sveltestrap';
	import { appConfig } from '$lib/stores/config.svelte';

	interface Props {
		kind: 'liga' | 'verein';
		id: number;
	}

	let { kind, id }: Props = $props();

	let open = $state(false);

	const link = $derived(
		appConfig.telegramBotUsername
			? `https://t.me/${encodeURIComponent(appConfig.telegramBotUsername)}?start=${kind}_${id}`
			: null
	);
</script>

{#if link}
	<Button color="primary" size="sm" onclick={() => (open = true)}>
		<Icon name="telegram" class="me-1" />{$_('telegram_subscribe.button')}
	</Button>

	<Modal isOpen={open} toggle={() => (open = false)}>
		<ModalHeader toggle={() => (open = false)}>{$_('telegram_subscribe.title')}</ModalHeader>
		<ModalBody>
			<p>{$_('telegram_subscribe.intro')}</p>
			<h6>{$_('telegram_subscribe.privacy_title')}</h6>
			<ul class="mb-0">
				<li>{$_('telegram_subscribe.privacy_stored')}</li>
				<li>{$_('telegram_subscribe.privacy_third_party')}</li>
				<li>{$_('telegram_subscribe.privacy_unsubscribe')}</li>
			</ul>
		</ModalBody>
		<ModalFooter>
			<Button color="secondary" onclick={() => (open = false)}>
				<Icon name="x-lg" class="me-1" />{$_('telegram_subscribe.cancel')}
			</Button>
			<Button
				color="primary"
				href={link}
				target="_blank"
				rel="noopener noreferrer"
				onclick={() => (open = false)}
			>
				<Icon name="telegram" class="me-1" />{$_('telegram_subscribe.open')}
			</Button>
		</ModalFooter>
	</Modal>
{/if}
