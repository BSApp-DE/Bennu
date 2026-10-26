<script lang="ts">
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';

	let { children } = $props();

	// In der aktiven Rolle Ausrichter gibt es keine Verwaltung (Schützen werden nur über die
	// Durchführung nachgemeldet). Der Ausrichter hat zwar view_verein/view_vereinsmitglied (die
	// Durchführung braucht sie), die Verwaltungsseiten liefern ihm aber nur Fehler — daher auch
	// bei direktem Aufruf der URL umleiten.
	const gesperrt = $derived(auth.activeRole === 'AUSRICHTER');

	$effect(() => {
		if (auth.initialized && gesperrt) goto('/');
	});
</script>

<!-- Kinder erst nach der Auth-Initialisierung rendern: sonst würden sie (und ihre API-Aufrufe)
	für einen Ausrichter kurz mounten, bevor die aktive Rolle bekannt ist. -->
{#if auth.initialized && !gesperrt}
	{@render children()}
{/if}
