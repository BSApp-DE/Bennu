<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import { vereineApi } from '$lib/api/vereinsverwaltung';
	import { APIError } from '$lib/api/client';
	import {
		Container,
		Card,
		CardBody,
		CardHeader,
		Button,
		Spinner,
		Icon
	} from '@sveltestrap/sveltestrap';
	import { normalizeUsername } from '$lib/utils/username';

	const token = $derived($page.params.token ?? '');

	let verein_name = $state('');
	let rolle = $state('');
	let email = $state('');
	let loading = $state(true);
	let expired = $state(false);

	let username = $state('');
	let password = $state('');
	let passwordConfirm = $state('');
	let submitting = $state(false);
	let success = $state(false);
	let errorMsg = $state('');
	let usernameHint = $state(false);

	$effect(() => {
		const normalized = normalizeUsername(username);
		if (normalized !== username) {
			usernameHint = true;
			username = normalized;
		}
	});

	onMount(async () => {
		try {
			const info = await vereineApi.getEinladung(token);
			email = info.email;
			verein_name = info.verein_name;
			rolle = info.rolle;
		} catch (e) {
			expired = true;
		} finally {
			loading = false;
		}
	});

	async function submit(e: Event) {
		e.preventDefault();
		errorMsg = '';
		if (password !== passwordConfirm) {
			errorMsg = 'Passwörter stimmen nicht überein.';
			return;
		}
		submitting = true;
		try {
			await vereineApi.registerViaEinladung(token, {
				username,
				password,
				password_confirm: passwordConfirm
			});
			success = true;
		} catch (e) {
			if (e instanceof APIError) {
				errorMsg =
					typeof e.data === 'object' && e.data !== null && 'detail' in e.data
						? String(e.data.detail)
						: 'Registrierung fehlgeschlagen.';
			} else {
				errorMsg = 'Registrierung fehlgeschlagen.';
			}
		} finally {
			submitting = false;
		}
	}
</script>

<Container class="py-5" style="max-width:480px">
	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if expired}
		<Card>
			<CardBody class="text-center py-5">
				<Icon name="exclamation-triangle" class="text-danger mb-3" style="font-size:3rem;" />
				<h4 class="mb-2">{$_('vereine.einladung_page_title')}</h4>
				<p class="text-muted">{$_('vereine.einladung_page_expired')}</p>
			</CardBody>
		</Card>
	{:else if success}
		<Card>
			<CardBody class="text-center py-5">
				<Icon name="check-circle-fill" class="text-success mb-3" style="font-size:3rem;" />
				<h4 class="mb-2">{$_('vereine.einladung_page_title')}</h4>
				<p class="text-muted mb-4">{$_('vereine.einladung_page_success')}</p>
				<Button color="primary" onclick={() => goto('/login')}>
					<Icon name="box-arrow-in-right" class="me-1" />Zur Anmeldung
				</Button>
			</CardBody>
		</Card>
	{:else}
		<Card>
			<CardHeader class="fw-semibold">
				<Icon name="envelope-open" class="me-2" />{$_('vereine.einladung_page_title')}
			</CardHeader>
			<CardBody>
				<p class="text-muted mb-4">
					{$_('vereine.einladung_page_subtitle', { values: { verein: verein_name, rolle } })}
				</p>
				<div class="alert alert-info d-flex align-items-center gap-2 py-2">
					<Icon name="envelope" />
					<span class="small">{email}</span>
				</div>

				{#if errorMsg}
					<div class="alert alert-danger py-2">{errorMsg}</div>
				{/if}

				<form onsubmit={submit}>
					<div class="mb-3">
						<label class="form-label" for="inv-username"
							>{$_('vereine.einladung_page_username')}</label
						>
						<input
							id="inv-username"
							type="text"
							class="form-control"
							bind:value={username}
							required
							autocomplete="username"
						/>
						{#if usernameHint}
							<p class="form-text text-warning">{$_('common.username_hint')}</p>
						{/if}
					</div>
					<div class="mb-3">
						<label class="form-label" for="inv-password"
							>{$_('vereine.einladung_page_password')}</label
						>
						<input
							id="inv-password"
							type="password"
							class="form-control"
							bind:value={password}
							required
							autocomplete="new-password"
						/>
					</div>
					<div class="mb-4">
						<label class="form-label" for="inv-confirm"
							>{$_('vereine.einladung_page_confirm')}</label
						>
						<input
							id="inv-confirm"
							type="password"
							class="form-control"
							bind:value={passwordConfirm}
							required
							autocomplete="new-password"
						/>
					</div>
					<Button
						type="submit"
						color="success"
						class="w-100"
						disabled={submitting || !username || !password}
					>
						{#if submitting}
							<Spinner size="sm" class="me-1" />{$_('vereine.einladung_page_submitting')}
						{:else}
							<Icon name="person-check" class="me-1" />{$_('vereine.einladung_page_submit')}
						{/if}
					</Button>
				</form>
			</CardBody>
		</Card>
	{/if}
</Container>
