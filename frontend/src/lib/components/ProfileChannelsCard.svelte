<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onDestroy, onMount } from 'svelte';
	import {
		Card,
		CardBody,
		CardHeader,
		Button,
		FormGroup,
		Icon,
		Spinner
	} from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import { auth } from '$lib/stores/auth.svelte';
	import { appConfig } from '$lib/stores/config.svelte';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import { profileApi } from '$lib/api/profile';
	import { telegramApi, type TelegramLinkToken } from '$lib/api/telegram';
	import type { NotificationChannel } from '$lib/api/auth';

	const POLL_INTERVAL_MS = 3000;

	let linked = $state(false);
	let statusLoaded = $state(false);
	let saving = $state(false);
	let connecting = $state(false);
	let linkToken = $state<TelegramLinkToken | null>(null);
	let confirmOpen = $state(false);
	let disconnecting = $state(false);
	let mfaChoice = $state<NotificationChannel>(auth.user?.mfa_channel ?? 'MAIL');
	let mfaPassword = $state('');
	let connectPassword = $state('');
	let mfaSaving = $state(false);
	let pollTimer: ReturnType<typeof setInterval> | null = null;

	const channels = $derived<NotificationChannel[]>(auth.user?.notification_channels ?? ['MAIL']);
	const mailOn = $derived(channels.includes('MAIL'));
	const telegramOn = $derived(channels.includes('TELEGRAM'));

	function stopPolling() {
		if (pollTimer) clearInterval(pollTimer);
		pollTimer = null;
	}

	async function refreshStatus(): Promise<boolean> {
		try {
			const status = await telegramApi.getStatus(auth.accessToken!);
			linked = status.linked;
		} catch {
			// Status bleibt unverändert
		} finally {
			statusLoaded = true;
		}
		return linked;
	}

	onMount(() => {
		if (appConfig.telegramBotUsername && auth.accessToken) refreshStatus();
	});
	onDestroy(stopPolling);

	async function setChannels(next: NotificationChannel[]) {
		saving = true;
		try {
			auth.user = await profileApi.update(auth.accessToken!, { notification_channels: next });
			toasts.success($_('profile_telegram.channels_saved'));
		} catch (err) {
			toastFromError(err);
		} finally {
			saving = false;
		}
	}

	function toggle(channel: NotificationChannel, on: boolean) {
		const next = new Set(channels);
		if (on) next.add(channel);
		else next.delete(channel);
		if (next.size === 0) return;
		setChannels([...next]);
	}

	async function saveMfaChannel() {
		mfaSaving = true;
		try {
			auth.user = await profileApi.update(auth.accessToken!, {
				mfa_channel: mfaChoice,
				current_password: mfaPassword
			});
			mfaPassword = '';
			toasts.success($_('profile_telegram.mfa_saved'));
		} catch (err) {
			toastFromError(err);
		} finally {
			mfaSaving = false;
		}
	}

	async function connect() {
		connecting = true;
		try {
			linkToken = await telegramApi.createLinkToken(auth.accessToken!, connectPassword);
			connectPassword = '';
			stopPolling();
			pollTimer = setInterval(async () => {
				if (await refreshStatus()) {
					stopPolling();
					linkToken = null;
					toasts.success($_('profile_telegram.connected'));
				}
				if (linkToken && new Date(linkToken.expires_at).getTime() < Date.now()) {
					stopPolling();
					linkToken = null;
				}
			}, POLL_INTERVAL_MS);
		} catch (err) {
			toastFromError(err);
		} finally {
			connecting = false;
		}
	}

	async function disconnect() {
		disconnecting = true;
		try {
			await telegramApi.unlink(auth.accessToken!);
			linked = false;
			linkToken = null;
			stopPolling();
			// Backend schaltet Telegram ab und Mail an — aktuellen Stand nachladen
			const mine = auth.user;
			if (mine) auth.user = { ...mine, notification_channels: ['MAIL'], mfa_channel: 'MAIL' };
			mfaChoice = 'MAIL';
			toasts.success($_('profile_telegram.disconnected'));
			confirmOpen = false;
		} catch (err) {
			toastFromError(err);
		} finally {
			disconnecting = false;
		}
	}
</script>

{#if appConfig.telegramBotUsername}
	<Card class="shadow-sm" data-testid="channels-card">
		<CardHeader class="bg-transparent fw-semibold d-flex align-items-center gap-2">
			<Icon name="telegram" />
			{$_('profile_telegram.title')}
		</CardHeader>
		<CardBody>
			<p class="small text-muted mb-3">{$_('profile_telegram.hint')}</p>

			<FormGroup class="form-check form-switch">
				<input
					type="checkbox"
					role="switch"
					id="channel-mail"
					class="form-check-input"
					checked={mailOn}
					disabled={saving || (mailOn && !telegramOn)}
					onchange={(e) => toggle('MAIL', e.currentTarget.checked)}
				/>
				<label for="channel-mail" class="form-check-label">{$_('profile_telegram.mail')}</label>
			</FormGroup>

			<FormGroup class="form-check form-switch">
				<input
					type="checkbox"
					role="switch"
					id="channel-telegram"
					class="form-check-input"
					checked={telegramOn}
					disabled={saving || !linked || (telegramOn && !mailOn)}
					onchange={(e) => toggle('TELEGRAM', e.currentTarget.checked)}
				/>
				<label for="channel-telegram" class="form-check-label">
					{$_('profile_telegram.telegram')}
				</label>
			</FormGroup>
			{#if mailOn !== telegramOn}
				<p class="small text-muted">{$_('profile_telegram.last_channel')}</p>
			{/if}
			{#if statusLoaded && !linked}
				<p class="small text-muted">{$_('profile_telegram.need_link')}</p>
			{/if}

			<hr />

			{#if !statusLoaded}
				<Spinner size="sm" />
			{:else if linked}
				<p class="mb-3">
					<Icon name="check-circle-fill" class="text-success me-1" />
					{$_('profile_telegram.status_linked')}
				</p>
				<Button color="danger" onclick={() => (confirmOpen = true)}>
					<Icon name="trash" class="me-1" />{$_('profile_telegram.disconnect')}
				</Button>
			{:else}
				<p class="mb-3">{$_('profile_telegram.status_unlinked')}</p>
				{#if linkToken}
					<p class="small mb-2">{$_('profile_telegram.expires_hint')}</p>
					<Button
						color="primary"
						href={linkToken.deep_link}
						target="_blank"
						rel="noopener noreferrer"
						class="mb-2"
					>
						<Icon name="telegram" class="me-1" />{$_('profile_telegram.open_link')}
					</Button>
					<p class="small text-muted mb-0">
						<Spinner size="sm" class="me-1" />{$_('profile_telegram.waiting')}
					</p>
				{:else}
					<FormGroup>
						<label for="connect-password" class="form-label">
							{$_('profile_telegram.connect_password')}
						</label>
						<input
							type="password"
							id="connect-password"
							class="form-control"
							autocomplete="current-password"
							bind:value={connectPassword}
						/>
					</FormGroup>
					<Button color="primary" onclick={connect} disabled={connecting || !connectPassword}>
						<Icon name="telegram" class="me-1" />{$_('profile_telegram.connect')}
					</Button>
				{/if}
			{/if}

			<hr />

			<h6>{$_('profile_telegram.mfa_title')}</h6>
			<p class="small text-muted">{$_('profile_telegram.mfa_hint')}</p>
			<FormGroup class="form-check">
				<input
					type="radio"
					id="mfa-mail"
					name="mfa-channel"
					class="form-check-input"
					checked={mfaChoice === 'MAIL'}
					onchange={() => (mfaChoice = 'MAIL')}
				/>
				<label for="mfa-mail" class="form-check-label">{$_('profile_telegram.mfa_mail')}</label>
			</FormGroup>
			<FormGroup class="form-check">
				<input
					type="radio"
					id="mfa-telegram"
					name="mfa-channel"
					class="form-check-input"
					checked={mfaChoice === 'TELEGRAM'}
					disabled={!linked}
					onchange={() => (mfaChoice = 'TELEGRAM')}
				/>
				<label for="mfa-telegram" class="form-check-label">
					{$_('profile_telegram.mfa_telegram')}
				</label>
			</FormGroup>
			<FormGroup>
				<label for="mfa-password" class="form-label">{$_('profile_telegram.mfa_password')}</label>
				<input
					type="password"
					id="mfa-password"
					class="form-control"
					autocomplete="current-password"
					bind:value={mfaPassword}
				/>
			</FormGroup>
			<Button
				color="success"
				onclick={saveMfaChannel}
				disabled={mfaSaving || !mfaPassword || mfaChoice === (auth.user?.mfa_channel ?? 'MAIL')}
			>
				{#if mfaSaving}<Spinner size="sm" class="me-1" />{/if}
				{$_('profile_telegram.mfa_apply')}
			</Button>

			<p class="small text-muted mt-3 mb-0">{$_('profile_telegram.privacy')}</p>
		</CardBody>
	</Card>

	<ConfirmModal
		open={confirmOpen}
		title={$_('profile_telegram.disconnect_title')}
		message={$_('profile_telegram.disconnect_message')}
		confirmLabel={$_('profile_telegram.disconnect_confirm')}
		loading={disconnecting}
		onConfirm={disconnect}
		onCancel={() => (confirmOpen = false)}
	/>
{/if}
