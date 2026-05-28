<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { profileApi } from '$lib/api/profile';
	import { APIError } from '$lib/api/client';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
		Container,
		Row,
		Col,
		Card,
		CardBody,
		Form,
		Button,
		Spinner,
		Badge
	} from '@sveltestrap/sveltestrap';
	import FormField from '$lib/components/FormField.svelte';

	let email = $state(auth.user?.email ?? '');
	let emailSaving = $state(false);

	let currentPassword = $state('');
	let newPassword = $state('');
	let confirmPassword = $state('');
	let pwSaving = $state(false);

	$effect(() => {
		if (auth.initialized && !auth.isAuthenticated) goto('/login');
	});

	$effect(() => {
		if (auth.user?.email) email = auth.user.email;
	});

	async function saveEmail(e: Event) {
		e.preventDefault();
		emailSaving = true;
		try {
			const updated = await profileApi.update(auth.accessToken!, { email });
			auth.user = updated;
			toasts.success($_('profile.email_updated'));
		} catch (err) {
			toastFromError(err);
		} finally {
			emailSaving = false;
		}
	}

	async function changePassword(e: Event) {
		e.preventDefault();
		pwSaving = true;
		try {
			await profileApi.changePassword(auth.accessToken!, {
				current_password: currentPassword,
				new_password: newPassword,
				new_password_confirm: confirmPassword
			});
			toasts.success($_('profile.password_changed'));
			currentPassword = '';
			newPassword = '';
			confirmPassword = '';
		} catch (err) {
			if (err instanceof APIError && err.status === 400) {
				const detail = (err.data as { detail?: string })?.detail ?? '';
				const msgKey = detail.toLowerCase().includes('incorrect')
					? 'profile.error_wrong_password'
					: 'profile.error_failed';
				toasts.error($_(msgKey));
			} else {
				toastFromError(err);
			}
		} finally {
			pwSaving = false;
		}
	}
</script>

<Container class="py-4">
	<h4 class="mb-4">{$_('profile.title')}</h4>
	<Row>
		<Col lg={6} class="mb-4">
			<Card class="h-100 shadow-sm">
				<CardBody class="p-4">
					<h6 class="text-muted text-uppercase small fw-semibold mb-3">
						{$_('profile.section_info')}
					</h6>

					<div class="mb-3">
						<p class="small fw-medium text-secondary mb-1">{$_('profile.username')}</p>
						<p class="mb-0 fw-semibold">{auth.user?.username}</p>
					</div>

					<div class="mb-4">
						<p class="small fw-medium text-secondary mb-1">{$_('profile.groups')}</p>
						<div class="d-flex flex-wrap gap-1">
							{#if auth.user?.groups.length}
								{#each auth.user.groups as group}
									<Badge color="secondary">{group}</Badge>
								{/each}
							{:else}
								<span class="text-muted small">{$_('profile.no_groups')}</span>
							{/if}
						</div>
					</div>

					<hr />

					<Form onsubmit={saveEmail}>
						<FormField
							id="email"
							label={$_('profile.email')}
							type="email"
							bind:value={email}
							placeholder={$_('profile.email_placeholder')}
							required
							autocomplete="email"
							icon="envelope"
						/>
						<Button type="submit" color="success" disabled={emailSaving}>
							{#if emailSaving}
								<Spinner size="sm" class="me-2" />{$_('profile.saving')}
							{:else}
								{$_('profile.save')}
							{/if}
						</Button>
					</Form>
				</CardBody>
			</Card>
		</Col>

		<Col lg={6} class="mb-4">
			<Card class="h-100 shadow-sm">
				<CardBody class="p-4">
					<h6 class="text-muted text-uppercase small fw-semibold mb-3">
						{$_('profile.section_password')}
					</h6>
					<Form onsubmit={changePassword}>
						<FormField
							id="current-password"
							label={$_('profile.current_password')}
							type="password"
							bind:value={currentPassword}
							placeholder="••••••••"
							required
							autocomplete="current-password"
							icon="lock"
						/>
						<FormField
							id="new-password"
							label={$_('profile.new_password')}
							type="password"
							bind:value={newPassword}
							placeholder="••••••••"
							required
							autocomplete="new-password"
							icon="lock"
						/>
						<FormField
							id="confirm-password"
							label={$_('profile.confirm_password')}
							type="password"
							bind:value={confirmPassword}
							placeholder="••••••••"
							required
							autocomplete="new-password"
							icon="lock-fill"
						/>
						<Button type="submit" color="success" disabled={pwSaving}>
							{#if pwSaving}
								<Spinner size="sm" class="me-2" />{$_('profile.saving')}
							{:else}
								{$_('profile.save')}
							{/if}
						</Button>
					</Form>
				</CardBody>
			</Card>
		</Col>
	</Row>
</Container>