<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { FormGroup, Label, Input, FormText } from '@sveltestrap/sveltestrap';
	import { NATIONEN } from '$lib/i18n/nationen';
	import { GEBURTSJAHR_MIN, aktuellesJahr } from '$lib/utils/geburtsjahr';

	interface Props {
		vorname: string;
		nachname: string;
		geburtsjahr: number | null;
		nationalitaet: string;
		mitgliedsnummerSuffix: string;
		mitgliedsnummerPrefix: string;
		beitrittsdatum: string;
	}

	let {
		vorname = $bindable(),
		nachname = $bindable(),
		geburtsjahr = $bindable(),
		nationalitaet = $bindable(),
		mitgliedsnummerSuffix = $bindable(),
		// Präfix-Anzeige entfernt (Issue #22) — Prop bleibt Teil der API, da Aufrufer
		// (Mitglieder-Formular, NachmeldungModal) ihn weiterhin übergeben.
		// eslint-disable-next-line @typescript-eslint/no-unused-vars
		mitgliedsnummerPrefix,
		beitrittsdatum = $bindable()
	}: Props = $props();

	// Mitgliedsnummer-Suffix: Leerzeichen beim Tippen entfernen (Geschäftsregel)
	function onMitgliedsnummerInput(e: Event) {
		const input = e.target as HTMLInputElement;
		mitgliedsnummerSuffix = input.value.replace(/\s/g, '');
	}
</script>

<div class="row g-3">
	<div class="col-md-6">
		<FormGroup>
			<Label for="vorname">{$_('mitglieder.vorname')} *</Label>
			<Input
				id="vorname"
				type="text"
				bind:value={vorname}
				placeholder={$_('mitglieder.vorname_placeholder')}
				required
				pattern="(?=.*[A-Za-zäÄüÜöÖß])[A-Za-zäÄüÜöÖß\-\ \(\)]{'{1,50}'}"
				maxlength={50}
			/>
		</FormGroup>
	</div>
	<div class="col-md-6">
		<FormGroup>
			<Label for="nachname">{$_('mitglieder.nachname')} *</Label>
			<Input
				id="nachname"
				type="text"
				bind:value={nachname}
				placeholder={$_('mitglieder.nachname_placeholder')}
				required
				pattern="(?=.*[A-Za-zäÄüÜöÖß])[A-Za-zäÄüÜöÖß\-\ \(\)]{'{1,50}'}"
				maxlength={50}
			/>
		</FormGroup>
	</div>
</div>

<div class="row g-3">
	<div class="col-md-6">
		<FormGroup>
			<Label for="geburtsjahr">{$_('mitglieder.geburtsjahr')} *</Label>
			<Input
				id="geburtsjahr"
				type="number"
				bind:value={geburtsjahr}
				min={GEBURTSJAHR_MIN}
				max={aktuellesJahr()}
				step={1}
				placeholder="1990"
				required
			/>
			<FormText>{$_('mitglieder.geburtsjahr_hint', { values: { jahr: aktuellesJahr() } })}</FormText
			>
		</FormGroup>
	</div>
	<div class="col-md-6">
		<FormGroup>
			<Label for="beitrittsdatum">{$_('mitglieder.beitrittsdatum')} *</Label>
			<Input id="beitrittsdatum" type="date" bind:value={beitrittsdatum} required />
		</FormGroup>
	</div>
</div>

<FormGroup>
	<Label for="mitgliedsnummer">{$_('mitglieder.mitgliedsnummer')} *</Label>
	<Input
		id="mitgliedsnummer"
		type="text"
		value={mitgliedsnummerSuffix}
		oninput={onMitgliedsnummerInput}
		placeholder={$_('mitglieder.mitgliedsnummer_placeholder')}
		required
		pattern="(?=.*[0-9])[A-Za-z0-9\-_]{'{1,50}'}"
		maxlength={50}
		style="font-family: monospace"
	/>
	<FormText>{$_('mitglieder.mitgliedsnummer_hint')}</FormText>
</FormGroup>

<FormGroup>
	<Label for="nationalitaet">{$_('mitglieder.nationalitaet')} *</Label>
	<Input id="nationalitaet" type="select" bind:value={nationalitaet} required>
		{#each NATIONEN as n (n.code)}
			<option value={n.code}>{n.name} ({n.code})</option>
		{/each}
	</Input>
</FormGroup>
