<script lang="ts">
	// Wrapper für die bindbaren Props von MitgliedFormFields (Test-Helfer)
	import MitgliedFormFields from '$lib/components/MitgliedFormFields.svelte';

	let { startJahr = null }: { startJahr?: number | null } = $props();

	let vorname = $state('');
	let nachname = $state('');
	// Startwert wird bewusst nur einmal übernommen
	// svelte-ignore state_referenced_locally
	let geburtsjahr = $state<number | null>(startJahr);
	let nationalitaet = $state('DE');
	let mitgliedsnummerSuffix = $state('');
	let beitrittsdatum = $state('2020-01-01');
</script>

<MitgliedFormFields
	bind:vorname
	bind:nachname
	bind:geburtsjahr
	bind:nationalitaet
	bind:mitgliedsnummerSuffix
	bind:beitrittsdatum
	mitgliedsnummerPrefix="TV1-"
/>
<output data-testid="wert">{geburtsjahr === null ? 'leer' : geburtsjahr}</output>
