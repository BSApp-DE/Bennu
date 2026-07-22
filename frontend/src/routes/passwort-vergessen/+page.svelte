<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { authApi } from '$lib/api/auth';
	import { Button, Form, Spinner, Icon } from '@sveltestrap/sveltestrap';
	import AuthCard from '$lib/components/AuthCard.svelte';
	import FormField from '$lib/components/FormField.svelte';

	let email = $state('');
	let submitting = $state(false);
	let submitted = $state(false);

	// Issue #121 — Enumeration-Schutz: Erfolgsmeldung wird immer angezeigt, unabhängig vom
	// Backend-Ergebnis (das selbst ebenfalls immer identisch 204 antwortet). Kein Branching auf
	// Erfolg/Fehler der E-Mail-Suche, auch nicht bei Netzwerk-/Serverfehlern — sonst könnte ein
	// Angreifer aus einer sichtbaren Fehlermeldung auf die Existenz einer E-Mail schließen.
	async function handleSubmit(e: Event) {
		e.preventDefault();
		if (submitting) return;
		submitting = true;
		try {
			await authApi.requestPasswordReset(email);
		} catch {
			// bewusst ignoriert, siehe Kommentar oben
		} finally {
			submitting = false;
			submitted = true;
		}
	}
</script>

<AuthCard title={$_('passwort_vergessen.title')}>
	{#if submitted}
		<p class="text-center text-success">{$_('passwort_vergessen.success')}</p>
		<p class="text-center text-muted small mt-3 mb-0">
			<a href="/login" class="text-decoration-none">{$_('passwort_vergessen.back_to_login')}</a>
		</p>
	{:else}
		<Form onsubmit={handleSubmit}>
			<FormField
				id="email"
				label={$_('passwort_vergessen.email')}
				type="email"
				bind:value={email}
				placeholder={$_('passwort_vergessen.email_placeholder')}
				required
				autocomplete="email"
				icon="envelope"
			/>
			<Button type="submit" color="primary" class="w-100 mt-1" disabled={submitting}>
				{#if submitting}
					<Spinner size="sm" class="me-2" />{$_('passwort_vergessen.loading')}
				{:else}
					<Icon name="send" class="me-1" />{$_('passwort_vergessen.submit')}
				{/if}
			</Button>
		</Form>
		<p class="text-center text-muted small mt-3 mb-0">
			<a href="/login" class="text-decoration-none">{$_('passwort_vergessen.back_to_login')}</a>
		</p>
	{/if}
</AuthCard>
