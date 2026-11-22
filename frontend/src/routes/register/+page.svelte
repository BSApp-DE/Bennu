<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { auth } from '$lib/stores/auth.svelte';
	import { appConfig } from '$lib/stores/config.svelte';
	import { goto } from '$app/navigation';
	import { APIError } from '$lib/api/client';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import { onDestroy, onMount } from 'svelte';
	import { publicApi, type PublicRegion } from '$lib/api/public';
	import { Button, Form, FormGroup, Input, Label, Spinner } from '@sveltestrap/sveltestrap';
	import AuthCard from '$lib/components/AuthCard.svelte';
	import FormField from '$lib/components/FormField.svelte';
	import { normalizeUsername } from '$lib/utils/username';
	import { CaptchaUnsupportedError, startCaptcha, type CaptchaController } from '$lib/captcha';

	let username = $state('');
	let email = $state('');
	let password = $state('');
	let passwordConfirm = $state('');
	let vereinName = $state('');
	let vereinNummer = $state('');
	let regionId = $state<number | null>(null);
	let regionen = $state<PublicRegion[]>([]);
	// Alle Regionen (nur zum Auflösen der übergeordneten Region bei gleichnamigen Einträgen).
	let alleRegionen = $state<PublicRegion[]>([]);
	let regionenLoading = $state(true);
	let success = $state(false);
	let usernameHint = $state(false);
	// Issue #86 — unsichtbares Captcha: Honeypot (muss leer bleiben) + Proof-of-Work im Hintergrund.
	let website = $state('');
	let captchaBusy = $state(false);
	let captcha: CaptchaController | null = null;

	// Die Vereinskennung (Regionskürzel-Präfix + Vereinsnummer, max. 20 Zeichen) bildet das Backend;
	// dem Endanwender wird der Präfix bewusst nicht angezeigt, er begrenzt nur still die Eingabelänge.
	const identifierPrefix = $derived(
		regionen.find((r) => r.id === regionId)?.full_abbreviation ?? ''
	);
	const nummerMaxLength = $derived(Math.max(1, 20 - identifierPrefix.length));
	const canSubmit = $derived(
		!!(
			username &&
			email &&
			password &&
			passwordConfirm &&
			vereinName.trim() &&
			regionId !== null &&
			vereinNummer.trim()
		)
	);

	// Komplette Kette der gewählten Region (von der obersten bis zur gewählten Region), damit auch bei
	// gleichnamigen Regionen jederzeit klar ist, wo sie in der Hierarchie liegt. Leer, solange die
	// vollständige Regionsliste nicht geladen ist oder die Region keine Oberregion hat.
	const regionKette = $derived.by(() => {
		const kette: string[] = [];
		const gesehen = new Set<number>();
		let aktuell = alleRegionen.find((r) => r.id === regionId);
		while (aktuell && !gesehen.has(aktuell.id)) {
			gesehen.add(aktuell.id);
			kette.unshift(aktuell.name);
			const parentId = aktuell.parent_id;
			aktuell = parentId === null ? undefined : alleRegionen.find((r) => r.id === parentId);
		}
		return kette.length > 1 ? kette.join(' › ') : '';
	});

	// Gleichnamige Regionen: die übergeordnete Region in Klammern ergänzen, damit sie unterscheidbar sind.
	function regionLabel(r: PublicRegion): string {
		const gleichnamig = regionen.filter((x) => x.name === r.name).length > 1;
		const parent = alleRegionen.find((x) => x.id === r.parent_id);
		return gleichnamig && parent ? `${r.name} (${parent.name})` : r.name;
	}

	onMount(async () => {
		// Die Elternnamen sind nur eine Beschriftungshilfe — scheitert das Laden, bleibt es bei den Namen.
		const alle = publicApi
			.listRegionen()
			.then((list) => (alleRegionen = list))
			.catch(() => undefined);
		try {
			const list = await publicApi.getUntersteRegionen();
			await alle;
			const parentName = (r: PublicRegion) =>
				alleRegionen.find((x) => x.id === r.parent_id)?.name ?? '';
			regionen = [...list].sort(
				(a, b) =>
					a.name.localeCompare(b.name, 'de') || parentName(a).localeCompare(parentName(b), 'de')
			);
		} catch (err) {
			toastFromError(err);
		} finally {
			regionenLoading = false;
		}
	});

	$effect(() => {
		if (appConfig.loaded && !appConfig.allowRegistration) {
			goto('/login');
		} else if (appConfig.loaded && appConfig.allowRegistration && !captcha) {
			captcha = startCaptcha();
		}
	});

	onDestroy(() => captcha?.dispose());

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
		if (regionId === null) return;

		try {
			captchaBusy = true;
			let solution = null;
			try {
				solution = (await captcha?.solution()) ?? null;
			} catch (err) {
				toasts.error(
					$_(
						err instanceof CaptchaUnsupportedError
							? 'register.captcha_unsupported'
							: 'register.captcha_error'
					)
				);
				return;
			} finally {
				captchaBusy = false;
			}
			await auth.register(
				username,
				email,
				password,
				passwordConfirm,
				vereinName.trim(),
				vereinNummer.trim(),
				regionId as number,
				solution,
				website
			);
			success = true;
			setTimeout(() => goto('/login'), 2000);
		} catch (err) {
			toastFromError(err);
		} finally {
			// Eine Lösung gilt nur einmal (auch bei fehlgeschlagener Registrierung, z. B. 409).
			captcha?.refresh();
		}
	}
</script>

<AuthCard title={$_('register.title')}>
	{#if success}
		<p class="text-center text-success fw-semibold">{$_('register.success')}</p>
	{:else}
		<Form onsubmit={handleSubmit}>
			<p class="text-muted small">{$_('register.intro')}</p>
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
			<hr />
			<FormField
				id="verein-name"
				label={$_('register.verein_name')}
				bind:value={vereinName}
				placeholder={$_('register.verein_name_placeholder')}
				required
				icon="building"
				maxlength={50}
			/>
			<FormGroup>
				<Label for="region">{$_('register.region')}</Label>
				<select
					id="region"
					class="form-select"
					required
					disabled={regionenLoading}
					value={regionId ?? ''}
					onchange={(e) => {
						const v = e.currentTarget.value;
						regionId = v === '' ? null : Number(v);
					}}
				>
					<option value="">
						{regionenLoading ? $_('register.region_loading') : $_('register.region_placeholder')}
					</option>
					{#each regionen as r (r.id)}
						<option value={r.id}>{regionLabel(r)}</option>
					{/each}
				</select>
				{#if regionKette}
					<div class="form-text" data-testid="region-kette">
						{$_('register.region_kette', { values: { pfad: regionKette } })}
					</div>
				{/if}
				<div class="form-text text-muted">{$_('register.region_hint')}</div>
			</FormGroup>
			<FormGroup>
				<Label for="verein-nummer">{$_('register.verein_nummer')}</Label>
				<Input
					id="verein-nummer"
					type="text"
					bind:value={vereinNummer}
					placeholder={$_('register.verein_nummer_placeholder')}
					required
					pattern={'[A-Z0-9]{1,20}'}
					maxlength={nummerMaxLength}
					style="font-family: monospace"
				/>
				<div class="form-text text-muted">{$_('register.verein_nummer_hint')}</div>
			</FormGroup>
			<!-- Honeypot (Issue #86): für Nutzer und Screenreader unsichtbar, nicht fokussierbar. -->
			<div class="visually-hidden" aria-hidden="true">
				<Input
					type="text"
					id="website"
					name="website"
					bind:value={website}
					autocomplete="off"
					tabindex={-1}
				/>
			</div>
			<Button
				type="submit"
				color="primary"
				class="w-100 mt-1"
				disabled={auth.loading || captchaBusy || !canSubmit}
			>
				{#if captchaBusy}
					<Spinner size="sm" class="me-2" />{$_('register.captcha_running')}
				{:else if auth.loading}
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
		<p class="text-center text-muted small mt-2 mb-0">
			<a href="/zugang-anfragen" class="text-decoration-none">{$_('zugang.link')}</a>
		</p>
	{/if}
</AuthCard>
