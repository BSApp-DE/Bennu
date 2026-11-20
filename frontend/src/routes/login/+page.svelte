<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { auth } from '$lib/stores/auth.svelte';
	import { authApi } from '$lib/api/auth';
	import { appConfig } from '$lib/stores/config.svelte';
	import { goto } from '$app/navigation';
	import { APIError } from '$lib/api/client';
	import { toasts } from '$lib/stores/toast.svelte';
	import { Button, Form, Spinner, Alert, Icon } from '@sveltestrap/sveltestrap';
	import AuthCard from '$lib/components/AuthCard.svelte';
	import FormField from '$lib/components/FormField.svelte';

	let username = $state('');
	let password = $state('');

	// MFA-Zustand
	let mfaToken = $state<string | null>(null);
	let mfaMethod = $state<'totp' | 'mail' | 'telegram' | null>(null);
	let mfaCode = $state('');
	let mfaResending = $state(false);

	const isMfaStep = $derived(mfaToken !== null);

	async function handleSubmit(e: Event) {
		e.preventDefault();
		if (isMfaStep) {
			await handleMfaVerify();
		} else {
			await handleLogin();
		}
	}

	async function handleLogin() {
		try {
			const mfa = await auth.login(username, password);
			if (mfa) {
				mfaToken = mfa.mfa_token;
				mfaMethod = mfa.method as 'totp' | 'mail' | 'telegram';
			} else {
				goto('/');
			}
		} catch (err) {
			const key =
				err instanceof APIError && err.status === 401
					? 'login.error_invalid'
					: err instanceof APIError
						? 'login.error_failed'
						: 'login.error_unexpected';
			toasts.error($_(key));
		}
	}

	async function handleMfaVerify() {
		if (!mfaToken || !mfaCode.trim()) return;
		try {
			await auth.completeMfa(mfaToken, mfaCode.trim());
			goto('/');
		} catch (err) {
			const key =
				err instanceof APIError && err.status === 401
					? 'login.mfa_error_invalid'
					: 'login.error_failed';
			toasts.error($_(key));
			mfaCode = '';
		}
	}

	async function resendMailOtp(viaMail = false) {
		if (!mfaToken) return;
		mfaResending = true;
		try {
			// Fallback (Issue #215): Code stattdessen per E-Mail, z. B. wenn Telegram nicht mehr da ist
			if (viaMail) {
				await authApi.mfaResend(mfaToken, 'MAIL');
				mfaMethod = 'mail';
			} else {
				await authApi.mfaResend(mfaToken);
			}
			toasts.success($_('login.mfa_resent'));
		} catch {
			toasts.error($_('login.error_failed'));
		} finally {
			mfaResending = false;
		}
	}

	function backToLogin() {
		mfaToken = null;
		mfaMethod = null;
		mfaCode = '';
		password = '';
	}
</script>

<AuthCard title={isMfaStep ? $_('login.mfa_title') : $_('login.title')}>
	{#if isMfaStep}
		<!-- ── MFA-Schritt ──────────────────────────────────────────────────── -->
		{#if mfaMethod === 'mail'}
			<Alert color="info" class="d-flex align-items-center gap-2 py-2">
				<Icon name="envelope" />
				<span class="small">{$_('login.mfa_mail_hint')}</span>
			</Alert>
		{:else if mfaMethod === 'telegram'}
			<Alert color="info" class="d-flex align-items-center gap-2 py-2">
				<Icon name="telegram" />
				<span class="small">{$_('login.mfa_telegram_hint')}</span>
			</Alert>
		{:else}
			<Alert color="info" class="d-flex align-items-center gap-2 py-2">
				<Icon name="shield-lock" />
				<span class="small">{$_('login.mfa_totp_hint')}</span>
			</Alert>
		{/if}

		<Form onsubmit={handleSubmit} class="mt-3">
			<FormField
				id="mfa-code"
				label={$_('login.mfa_code_label')}
				bind:value={mfaCode}
				placeholder={mfaMethod === 'totp' ? '000000' : '000000'}
				required
				autocomplete="one-time-code"
				icon="key"
			/>
			<Button
				type="submit"
				color="primary"
				class="w-100 mt-1"
				disabled={auth.loading || !mfaCode.trim()}
			>
				{#if auth.loading}
					<Spinner size="sm" class="me-2" />{$_('login.loading')}
				{:else}
					<Icon name="check-lg" class="me-1" />{$_('login.mfa_verify')}
				{/if}
			</Button>
		</Form>

		<div class="d-flex justify-content-between align-items-center mt-3">
			<button class="btn btn-link btn-sm text-muted p-0" onclick={backToLogin}>
				<Icon name="arrow-left" class="me-1" />{$_('login.mfa_back')}
			</button>
			{#if mfaMethod === 'mail' || mfaMethod === 'telegram'}
				<button
					class="btn btn-link btn-sm p-0"
					onclick={() => resendMailOtp()}
					disabled={mfaResending}
				>
					{#if mfaResending}<Spinner size="sm" class="me-1" />{/if}
					{$_('login.mfa_resend')}
				</button>
			{/if}
		</div>
		{#if mfaMethod === 'telegram'}
			<div class="mt-2">
				<button
					class="btn btn-link btn-sm p-0"
					onclick={() => resendMailOtp(true)}
					disabled={mfaResending}
				>
					<Icon name="envelope" class="me-1" />{$_('login.mfa_use_mail')}
				</button>
			</div>
		{/if}
	{:else}
		<!-- ── Login-Schritt ────────────────────────────────────────────────── -->
		<Form onsubmit={handleSubmit}>
			<FormField
				id="username"
				label={$_('login.username')}
				bind:value={username}
				placeholder={$_('login.username_placeholder')}
				required
				autocomplete="username"
				icon="person"
			/>
			<FormField
				id="password"
				label={$_('login.password')}
				type="password"
				bind:value={password}
				placeholder="••••••••"
				required
				autocomplete="current-password"
				icon="lock"
			/>
			<p class="text-end mb-2">
				<a href="/passwort-vergessen" class="text-decoration-none small"
					>{$_('login.forgot_password')}</a
				>
			</p>
			<Button type="submit" color="primary" class="w-100 mt-1" disabled={auth.loading}>
				{#if auth.loading}
					<Spinner size="sm" class="me-2" />{$_('login.loading')}
				{:else}
					{$_('login.submit')}
				{/if}
			</Button>
		</Form>
		{#if appConfig.allowRegistration}
			<p class="text-center text-muted small mt-3 mb-0">
				{$_('login.no_account')}
				<a href="/register" class="text-decoration-none">{$_('nav.register')}</a>
			</p>
		{/if}
		<p class="text-center text-muted small mt-2 mb-0">
			<a href="/zugang-anfragen" class="text-decoration-none">{$_('zugang.link')}</a>
		</p>
	{/if}
</AuthCard>
