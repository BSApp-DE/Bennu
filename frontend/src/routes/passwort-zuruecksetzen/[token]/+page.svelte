<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import { authApi } from '$lib/api/auth';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
		Container,
		Card,
		CardBody,
		CardHeader,
		Button,
		Spinner,
		Icon,
		Alert
	} from '@sveltestrap/sveltestrap';
	import FormField from '$lib/components/FormField.svelte';

	const token = $derived($page.params.token ?? '');

	let loading = $state(true);
	let tokenValid = $state(false);

	let password = $state('');
	let passwordConfirm = $state('');
	let submitting = $state(false);
	let mismatch = $state(false);

	onMount(async () => {
		try {
			const result = await authApi.validateResetToken(token);
			tokenValid = result.valid;
		} catch {
			tokenValid = false;
		} finally {
			loading = false;
		}
	});

	async function handleSubmit(e: Event) {
		e.preventDefault();
		mismatch = false;
		if (password !== passwordConfirm) {
			mismatch = true;
			return;
		}
		submitting = true;
		try {
			await authApi.resetPassword(token, password, passwordConfirm);
			toasts.success($_('passwort_zuruecksetzen.success_toast'));
			goto('/login');
		} catch (err) {
			toastFromError(err);
		} finally {
			submitting = false;
		}
	}
</script>

<Container class="py-5" style="max-width:480px">
	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if !tokenValid}
		<Card>
			<CardBody class="text-center py-5">
				<Icon name="exclamation-triangle" class="text-danger mb-3" style="font-size:3rem;" />
				<h4 class="mb-2">{$_('passwort_zuruecksetzen.token_invalid_title')}</h4>
				<p class="text-muted mb-4">{$_('passwort_zuruecksetzen.token_invalid_text')}</p>
				<Button color="primary" href="/passwort-vergessen">
					<Icon name="arrow-repeat" class="me-1" />{$_('passwort_zuruecksetzen.request_new_link')}
				</Button>
			</CardBody>
		</Card>
	{:else}
		<Card>
			<CardHeader class="fw-semibold">
				<Icon name="key" class="me-2" />{$_('passwort_zuruecksetzen.title')}
			</CardHeader>
			<CardBody>
				{#if mismatch}
					<Alert color="danger" class="py-2">{$_('passwort_zuruecksetzen.error_mismatch')}</Alert>
				{/if}
				<form onsubmit={handleSubmit}>
					<FormField
						id="password"
						label={$_('passwort_zuruecksetzen.password')}
						type="password"
						bind:value={password}
						placeholder="••••••••"
						required
						autocomplete="new-password"
						icon="lock"
					/>
					<FormField
						id="password-confirm"
						label={$_('passwort_zuruecksetzen.password_confirm')}
						type="password"
						bind:value={passwordConfirm}
						placeholder="••••••••"
						required
						autocomplete="new-password"
						icon="lock"
					/>
					<Button
						type="submit"
						color="success"
						class="w-100 mt-1"
						disabled={submitting || !password || !passwordConfirm}
					>
						{#if submitting}
							<Spinner size="sm" class="me-1" />{$_('passwort_zuruecksetzen.loading')}
						{:else}
							<Icon name="check-lg" class="me-1" />{$_('passwort_zuruecksetzen.submit')}
						{/if}
					</Button>
				</form>
			</CardBody>
		</Card>
	{/if}
</Container>
