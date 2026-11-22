<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onDestroy, onMount } from 'svelte';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import { publicApi, type PublicLiga } from '$lib/api/public';
	import { Alert, Button, Form, FormGroup, Input, Label, Spinner } from '@sveltestrap/sveltestrap';
	import AuthCard from '$lib/components/AuthCard.svelte';
	import FormField from '$lib/components/FormField.svelte';
	import RichTextEditor from '$lib/components/RichTextEditor.svelte';
	import { CaptchaUnsupportedError, startCaptcha, type CaptchaController } from '$lib/captcha';

	const NACHRICHT_MAX = 2000;
	const TELEFON_RE = /^[0-9+()\-/ ]{1,30}$/;

	let name = $state('');
	let email = $state('');
	let telefon = $state('');
	let region = $state('');
	let ligaId = $state<number | null>(null);
	let nachricht = $state('');
	let ligen = $state<PublicLiga[]>([]);
	let success = $state(false);
	let sending = $state(false);
	// Unsichtbares Captcha (Issue #86/#96): Honeypot (muss leer bleiben) + Proof-of-Work im Hintergrund.
	let website = $state('');
	let captchaBusy = $state(false);
	let captcha: CaptchaController | null = null;

	// Länge des reinen Textes (ohne Tags) — das Backend begrenzt ebenfalls den Klartext.
	// Beim serverseitigen Rendern (SSR) gibt es kein DOMParser — dort reicht das Entfernen der Tags,
	// im Browser wird der Text inkl. Entities exakt wie im Backend aufgelöst.
	function klartext(html: string): string {
		const text =
			typeof DOMParser === 'undefined'
				? html.replace(/<[^>]*>/g, ' ')
				: (new DOMParser().parseFromString(html, 'text/html').body.textContent ?? '');
		return text.replace(/\s+/g, ' ').trim();
	}
	const nachrichtLaenge = $derived(klartext(nachricht).length);
	const canSubmit = $derived(
		!!(name.trim() && email.trim() && region.trim() && nachrichtLaenge >= 1)
	);

	onMount(async () => {
		captcha = startCaptcha({ fetchChallenge: () => publicApi.getZugangCaptcha() });
		try {
			ligen = await publicApi.listLigen();
		} catch (e) {
			// Die Auswahl ist optional — ohne Liste bleibt „Keine übergeordnete Liga".
			toastFromError(e);
		}
	});

	onDestroy(() => captcha?.dispose());

	function reset() {
		name = '';
		email = '';
		telefon = '';
		region = '';
		ligaId = null;
		nachricht = '';
		website = '';
	}

	async function handleSubmit(e: Event) {
		e.preventDefault();
		if (!canSubmit || sending) return;
		const tel = telefon.trim();
		if (tel && !TELEFON_RE.test(tel)) {
			toasts.error($_('zugang.error_telefon'));
			return;
		}
		if (nachrichtLaenge > NACHRICHT_MAX) {
			toasts.error($_('zugang.error_nachricht_lang'));
			return;
		}

		success = false;
		sending = true;
		try {
			captchaBusy = true;
			let solution = null;
			try {
				solution = (await captcha?.solution()) ?? null;
			} catch (err) {
				toasts.error(
					$_(
						err instanceof CaptchaUnsupportedError
							? 'zugang.captcha_unsupported'
							: 'zugang.captcha_error'
					)
				);
				return;
			} finally {
				captchaBusy = false;
			}
			await publicApi.sendeZugangAnfrage({
				name: name.trim(),
				email: email.trim(),
				phone: tel || null,
				region: region.trim(),
				parent_league_id: ligaId,
				message: nachricht,
				captcha: solution,
				website
			});
			success = true;
			reset();
		} catch (err) {
			toastFromError(err);
		} finally {
			sending = false;
			// Eine Lösung gilt nur einmal (auch bei fehlgeschlagener Anfrage, z. B. 404/429).
			captcha?.refresh();
		}
	}
</script>

<svelte:head>
	<title>{$_('zugang.title')} – BSApp - Bennu</title>
</svelte:head>

<AuthCard title={$_('zugang.title')}>
	{#if success}
		<Alert color="success" class="mb-3">{$_('zugang.success')}</Alert>
	{/if}
	<Form onsubmit={handleSubmit}>
		<p class="text-muted small">{$_('zugang.intro')}</p>
		<FormField
			id="name"
			label={$_('zugang.name')}
			bind:value={name}
			placeholder={$_('zugang.name_placeholder')}
			required
			autocomplete="name"
			icon="person"
			maxlength={100}
		/>
		<FormField
			id="email"
			label={$_('zugang.email')}
			type="email"
			bind:value={email}
			placeholder={$_('zugang.email_placeholder')}
			required
			autocomplete="email"
			icon="envelope"
			maxlength={254}
		/>
		<FormField
			id="telefon"
			label={$_('zugang.telefon')}
			type="tel"
			bind:value={telefon}
			placeholder={$_('zugang.telefon_placeholder')}
			autocomplete="tel"
			icon="telephone"
			maxlength={30}
		/>
		<FormField
			id="region"
			label={$_('zugang.region')}
			bind:value={region}
			placeholder={$_('zugang.region_placeholder')}
			required
			icon="geo-alt"
			maxlength={100}
		/>
		<FormGroup>
			<Label for="liga">{$_('zugang.liga')}</Label>
			<select
				id="liga"
				class="form-select"
				value={ligaId ?? ''}
				onchange={(e) => {
					const v = e.currentTarget.value;
					ligaId = v === '' ? null : Number(v);
				}}
			>
				<option value="">{$_('zugang.liga_none')}</option>
				{#each ligen as l (l.id)}
					<option value={l.id}>{l.name} ({l.region_name})</option>
				{/each}
			</select>
		</FormGroup>
		<FormGroup>
			<div class="form-label">{$_('zugang.nachricht')}</div>
			<RichTextEditor bind:value={nachricht} />
			<div
				class="form-text text-end"
				class:text-danger={nachrichtLaenge > NACHRICHT_MAX}
				data-testid="nachricht-zaehler"
			>
				{nachrichtLaenge} / {NACHRICHT_MAX}
			</div>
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
			disabled={sending || captchaBusy || !canSubmit}
		>
			{#if captchaBusy}
				<Spinner size="sm" class="me-2" />{$_('zugang.captcha_running')}
			{:else if sending}
				<Spinner size="sm" class="me-2" />{$_('zugang.sending')}
			{:else}
				{$_('zugang.submit')}
			{/if}
		</Button>
	</Form>
	<p class="text-center text-muted small mt-3 mb-0">
		<a href="/login" class="text-decoration-none">{$_('zugang.back_to_login')}</a>
	</p>
</AuthCard>
