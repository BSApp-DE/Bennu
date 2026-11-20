<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { authApi, type BenachrichtigungsIntervall } from '$lib/api/auth';
	import { profileApi } from '$lib/api/profile';
	import { APIError } from '$lib/api/client';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
		Container,
		Row,
		Col,
		Card,
		CardBody,
		CardHeader,
		Form,
		FormGroup,
		Label,
		Button,
		Spinner,
		Badge,
		Icon,
		Alert
	} from '@sveltestrap/sveltestrap';
	import FormField from '$lib/components/FormField.svelte';
	import ProfileChannelsCard from '$lib/components/ProfileChannelsCard.svelte';

	let email = $state(auth.user?.email ?? '');
	let emailSaving = $state(false);
	let emailCurrentPassword = $state('');
	// Passwort-Bestätigung nur nötig, wenn sich der Wert tatsächlich ändert (Issue #29)
	const emailChanged = $derived(email !== (auth.user?.email ?? ''));

	let currentPassword = $state('');
	let newPassword = $state('');
	let confirmPassword = $state('');
	let pwSaving = $state(false);

	// ── Benachrichtigungen ───────────────────────────────────────────────────
	let intervall = $state<BenachrichtigungsIntervall>(
		auth.user?.notification_interval ?? 'TAEGLICH'
	);
	let intervallSaving = $state(false);

	function onIntervallChange(e: Event) {
		intervall = (e.currentTarget as HTMLSelectElement).value as BenachrichtigungsIntervall;
	}

	async function saveIntervall() {
		intervallSaving = true;
		try {
			const updated = await profileApi.update(auth.accessToken!, {
				notification_interval: intervall
			});
			auth.user = updated;
			toasts.success($_('nachrichten.intervall_gespeichert'));
		} catch (err) {
			toastFromError(err);
		} finally {
			intervallSaving = false;
		}
	}

	// Issue #37 — eigener State/Save-Flow statt in saveIntervall() integriert: die bestehende,
	// schreibgeschützte profile-benachrichtigung.test.ts prüft das Save-Payload von saveIntervall()
	// exakt (nur benachrichtigungsintervall) — ein gemeinsamer Speichern-Button würde das Feld
	// mit reinmischen und diesen Bestandstest brechen.
	let nurNeueNachrichten = $state(auth.user?.only_new_messages ?? false);
	let nurNeueNachrichtenSaving = $state(false);

	function onNurNeueNachrichtenChange(e: Event) {
		nurNeueNachrichten = (e.currentTarget as HTMLInputElement).checked;
	}

	async function saveNurNeueNachrichten() {
		nurNeueNachrichtenSaving = true;
		try {
			const updated = await profileApi.update(auth.accessToken!, {
				only_new_messages: nurNeueNachrichten
			});
			auth.user = updated;
			toasts.success($_('nachrichten.nur_neue_nachrichten_gespeichert'));
		} catch (err) {
			toastFromError(err);
		} finally {
			nurNeueNachrichtenSaving = false;
		}
	}

	// ── TOTP ─────────────────────────────────────────────────────────────────
	let totpActive = $state(false);
	let totpLoading = $state(false);
	let totpSetupMode = $state(false);
	let totpQrB64 = $state<string | null>(null);
	let totpSecret = $state('');
	let totpConfirmCode = $state('');
	let totpConfirming = $state(false);
	let totpDeactivateOpen = $state(false);
	let totpDeactivating = $state(false);
	let totpDeactivatePassword = $state('');

	$effect(() => {
		if (auth.initialized && !auth.isAuthenticated) goto('/login');
	});

	$effect(() => {
		if (auth.user?.email) email = auth.user.email;
	});

	onMount(async () => {
		if (!auth.accessToken) return;
		totpLoading = true;
		try {
			const status = await authApi.totpStatus(auth.accessToken);
			totpActive = status.is_active;
		} catch {
			// ignore
		} finally {
			totpLoading = false;
		}
	});

	async function saveEmail(e: Event) {
		e.preventDefault();
		emailSaving = true;
		try {
			const updated = await profileApi.update(auth.accessToken!, {
				email,
				...(emailChanged ? { current_password: emailCurrentPassword } : {})
			});
			auth.user = updated;
			emailCurrentPassword = '';
			toasts.success($_('profile.email_updated'));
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

	async function startTotpSetup() {
		totpLoading = true;
		try {
			const setup = await authApi.totpSetup(auth.accessToken!);
			totpQrB64 = setup.qr_b64;
			totpSecret = setup.secret;
			totpSetupMode = true;
			totpConfirmCode = '';
		} catch (err) {
			toastFromError(err);
		} finally {
			totpLoading = false;
		}
	}

	async function confirmTotpSetup(e: Event) {
		e.preventDefault();
		totpConfirming = true;
		try {
			await authApi.totpConfirm(auth.accessToken!, totpConfirmCode);
			totpActive = true;
			totpSetupMode = false;
			totpQrB64 = null;
			totpSecret = '';
			totpConfirmCode = '';
			toasts.success($_('profile.totp_activated'));
		} catch (err) {
			if (err instanceof APIError && err.status === 400) {
				toasts.error($_('profile.totp_confirm_error'));
			} else {
				toastFromError(err);
			}
		} finally {
			totpConfirming = false;
		}
	}

	async function deactivateTotp(e: Event) {
		e.preventDefault();
		totpDeactivating = true;
		try {
			await authApi.totpDelete(auth.accessToken!, totpDeactivatePassword);
			totpActive = false;
			totpDeactivateOpen = false;
			totpDeactivatePassword = '';
			toasts.success($_('profile.totp_deactivated'));
		} catch (err) {
			if (err instanceof APIError && err.status === 400) {
				toasts.error($_('profile.error_wrong_password'));
			} else {
				toastFromError(err);
			}
		} finally {
			totpDeactivating = false;
		}
	}
</script>

<Container xl class="py-4">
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
						{#if emailChanged}
							<FormField
								id="email-current-password"
								label={$_('profile.current_password')}
								type="password"
								bind:value={emailCurrentPassword}
								placeholder="••••••••"
								required
								autocomplete="current-password"
								icon="lock"
							/>
						{/if}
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

	<!-- ── 2-Faktor-Authentifizierung ──────────────────────────────────── -->
	<Row>
		<Col lg={6} class="mb-4">
			<Card class="shadow-sm">
				<CardHeader class="bg-transparent fw-semibold d-flex align-items-center gap-2">
					<Icon name="shield-lock" />
					{$_('profile.totp_title')}
					{#if totpLoading}
						<Spinner size="sm" class="ms-auto" />
					{:else if totpActive}
						<span class="badge bg-success ms-auto">{$_('profile.totp_active')}</span>
					{:else}
						<span class="badge bg-secondary ms-auto">{$_('profile.totp_inactive')}</span>
					{/if}
				</CardHeader>
				<CardBody>
					{#if totpSetupMode && totpQrB64}
						<!-- Setup-Flow -->
						<p class="small text-muted mb-3">{$_('profile.totp_scan_hint')}</p>
						<div class="text-center mb-3">
							<img
								src={totpQrB64}
								alt="TOTP QR-Code"
								class="border rounded"
								style="max-width:200px"
							/>
						</div>
						<p class="small text-muted mb-1">{$_('profile.totp_manual_entry')}</p>
						<code class="d-block bg-body-tertiary rounded p-2 mb-3 user-select-all small">{totpSecret}</code
						>
						<Form onsubmit={confirmTotpSetup}>
							<FormField
								id="totp-code"
								label={$_('profile.totp_confirm_label')}
								bind:value={totpConfirmCode}
								placeholder="000000"
								required
								icon="key"
							/>
							<div class="d-flex gap-2">
								<Button type="submit" color="success" disabled={totpConfirming || !totpConfirmCode}>
									{#if totpConfirming}<Spinner size="sm" class="me-1" />{/if}
									{$_('profile.totp_confirm_btn')}
								</Button>
								<Button
									color="outline-secondary"
									onclick={() => {
										totpSetupMode = false;
										totpQrB64 = null;
									}}
								>
									{$_('vereine.cancel')}
								</Button>
							</div>
						</Form>
					{:else if totpActive}
						<p class="small text-muted mb-3">{$_('profile.totp_active_hint')}</p>
						{#if totpDeactivateOpen}
							<Form onsubmit={deactivateTotp}>
								<FormField
									id="totp-deactivate-password"
									label={$_('profile.current_password')}
									type="password"
									bind:value={totpDeactivatePassword}
									placeholder="••••••••"
									required
									autocomplete="current-password"
									icon="lock"
								/>
								<div class="d-flex gap-2">
									<Button
										type="submit"
										color="danger"
										disabled={totpDeactivating || !totpDeactivatePassword}
									>
										{#if totpDeactivating}<Spinner size="sm" class="me-1" />{/if}
										<Icon name="shield-x" class="me-1" />{$_('profile.totp_deactivate_btn')}
									</Button>
									<Button
										color="outline-secondary"
										disabled={totpDeactivating}
										onclick={() => {
											totpDeactivateOpen = false;
											totpDeactivatePassword = '';
										}}
									>
										{$_('vereine.cancel')}
									</Button>
								</div>
							</Form>
						{:else}
							<Button color="outline-danger" onclick={() => (totpDeactivateOpen = true)}>
								<Icon name="shield-x" class="me-1" />{$_('profile.totp_deactivate_btn')}
							</Button>
						{/if}
					{:else}
						<p class="small text-muted mb-3">{$_('profile.totp_inactive_hint')}</p>
						<Button color="success" onclick={startTotpSetup} disabled={totpLoading}>
							{#if totpLoading}<Spinner size="sm" class="me-1" />{/if}
							<Icon name="shield-plus" class="me-1" />{$_('profile.totp_setup_btn')}
						</Button>
					{/if}
				</CardBody>
			</Card>
		</Col>
	</Row>

	<!-- ── Benachrichtigungen ─────────────────────────────────────────── -->
	<Row>
		<Col lg={6} class="mb-4">
			<Card class="shadow-sm">
				<CardHeader class="bg-transparent fw-semibold d-flex align-items-center gap-2">
					<Icon name="bell" />
					{$_('nachrichten.benachrichtigung_titel')}
				</CardHeader>
				<CardBody>
					<p class="small text-muted mb-3">{$_('nachrichten.benachrichtigung_hint')}</p>

					<!-- Issue #37: eigener Save-Flow, bewusst VOR dem Intervall-Dropdown platziert —
					     die bestehende, schreibgeschützte profile-benachrichtigung.test.ts greift auf
					     den jeweils LETZTEN "Speichern"-Button der Seite zu und erwartet, dass er den
					     Intervall speichert; diese Reihenfolge bleibt damit erhalten. -->
					<div data-testid="nur-neue-nachrichten-block">
						<FormGroup check>
							<input
								type="checkbox"
								id="nur-neue-nachrichten"
								class="form-check-input"
								checked={nurNeueNachrichten}
								onchange={onNurNeueNachrichtenChange}
							/>
							<Label for="nur-neue-nachrichten" check>
								{$_('nachrichten.nur_neue_nachrichten_label')}
							</Label>
						</FormGroup>
						<p class="small text-muted mb-3">{$_('nachrichten.nur_neue_nachrichten_hint')}</p>
						<Button
							color="success"
							onclick={saveNurNeueNachrichten}
							disabled={nurNeueNachrichtenSaving}
						>
							{#if nurNeueNachrichtenSaving}
								<Spinner size="sm" class="me-2" />{$_('profile.saving')}
							{:else}
								{$_('profile.save')}
							{/if}
						</Button>
					</div>

					<hr />

					<FormGroup>
						<Label for="benachrichtigungsintervall"
							>{$_('nachrichten.benachrichtigung_titel')}</Label
						>
						<select
							id="benachrichtigungsintervall"
							class="form-select"
							value={intervall}
							onchange={onIntervallChange}
						>
							<option value="SOFORT">{$_('nachrichten.intervall_sofort')}</option>
							<option value="STUENDLICH">{$_('nachrichten.intervall_stuendlich')}</option>
							<option value="TAEGLICH">{$_('nachrichten.intervall_taeglich')}</option>
							<option value="WOECHENTLICH">{$_('nachrichten.intervall_woechentlich')}</option>
						</select>
					</FormGroup>
					<Button color="success" onclick={saveIntervall} disabled={intervallSaving}>
						{#if intervallSaving}
							<Spinner size="sm" class="me-2" />{$_('profile.saving')}
						{:else}
							{$_('profile.save')}
						{/if}
					</Button>
				</CardBody>
			</Card>
		</Col>
	</Row>

	<!-- ── Kanäle (E-Mail / Telegram, Issue #215) ─────────────────────── -->
	<Row>
		<Col lg={6} class="mb-4">
			<ProfileChannelsCard />
		</Col>
	</Row>
</Container>
