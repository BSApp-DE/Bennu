<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { auth } from '$lib/stores/auth.svelte';
	import { appConfig } from '$lib/stores/config.svelte';
	import { goto } from '$app/navigation';
	import { APIError } from '$lib/api/client';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import { Button, Form, Spinner } from '@sveltestrap/sveltestrap';
	import AuthCard from '$lib/components/AuthCard.svelte';
	import FormField from '$lib/components/FormField.svelte';
	import { normalizeUsername } from '$lib/utils/username';

	let username = $state('');
	let email = $state('');
	let password = $state('');
	let passwordConfirm = $state('');
	let success = $state(false);
	let usernameHint = $state(false);

	$effect(() => {
		if (appConfig.loaded && !appConfig.allowRegistration) {
			goto('/login');
		}
	});

	$effect(() => {
		const normalized = normalizeUsername(username);
		if (normalized !== username) {
			usernameHint = true;
			username = normalized;
		}
	});

	async function handleSubmit(e: Event) {
		e.preventDefault();

		if (password !== passwordConfirm) {
			toasts.error($_('register.error_mismatch'));
			return;
		}

		try {
			await auth.register(username, email, password, passwordConfirm);
			success = true;
			setTimeout(() => goto('/login'), 2000);
		} catch (err) {
			toastFromError(err);
		}
	}
</script>

<AuthCard title={$_('register.title')}>
	{#if success}
		<p class="text-center text-success fw-semibold">{$_('register.success')}</p>
	{:else}
		<Form onsubmit={handleSubmit}>
			<FormField
				id="username"
				label={$_('register.username')}
				bind:value={username}
				placeholder={$_('register.username_placeholder')}
				required
				autocomplete="username"
				icon="person"
			/>
			{#if usernameHint}
				<p class="form-text text-warning">{$_('common.username_hint')}</p>
			{/if}
			<FormField
				id="email"
				label={$_('register.email')}
				type="email"
				bind:value={email}
				placeholder={$_('register.email_placeholder')}
				required
				autocomplete="email"
				icon="envelope"
			/>
			<FormField
				id="password"
				label={$_('register.password')}
				type="password"
				bind:value={password}
				placeholder="••••••••"
				required
				autocomplete="new-password"
				icon="lock"
			/>
			<FormField
				id="password-confirm"
				label={$_('register.password_confirm')}
				type="password"
				bind:value={passwordConfirm}
				placeholder="••••••••"
				required
				autocomplete="new-password"
				icon="lock"
			/>
			<Button type="submit" color="primary" class="w-100 mt-1" disabled={auth.loading}>
				{#if auth.loading}
					<Spinner size="sm" class="me-2" />{$_('register.loading')}
				{:else}
					{$_('register.submit')}
				{/if}
			</Button>
		</Form>
		<p class="text-center text-muted small mt-3 mb-0">
			{$_('register.have_account')}
			<a href="/login" class="text-decoration-none">{$_('nav.login')}</a>
		</p>
	{/if}
</AuthCard>
