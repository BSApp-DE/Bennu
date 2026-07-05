<script lang="ts">
	import { _ } from 'svelte-i18n';
	import {
		Badge,
		Card,
		CardBody,
		CardHeader,
		Icon,
		Spinner,
		Tooltip
	} from '@sveltestrap/sveltestrap';
	import type { Mannschaftsmitglied } from '$lib/api/wettkampf';

	interface Props {
		scheibennummer: number;
		mannschaftName: string;
		mannschaftId: number | null;
		mitglieder: Mannschaftsmitglied[];
		selected: Mannschaftsmitglied[];
		nrInput: string;
		color: 'primary' | 'secondary';
		inputId: string;
		siegerPlaceholderText: string | null;
		ontoggle: (mm: Mannschaftsmitglied) => void;
		onswap: (i: number, j: number) => void;
		onselectbynr: (input: string) => void;
	}
	let {
		scheibennummer,
		mannschaftName,
		mannschaftId,
		mitglieder,
		selected,
		nrInput = $bindable(),
		color,
		inputId,
		siegerPlaceholderText,
		ontoggle,
		onswap,
		onselectbynr
	}: Props = $props();
</script>

<Card class="shadow-sm border-0 h-100">
	<CardHeader class="bg-transparent fw-semibold d-flex justify-content-between align-items-center">
		<div class="d-flex align-items-center gap-2">
			<Badge {color}>{$_('schusszettel.scheibe', { values: { nr: scheibennummer } })}</Badge>
			{mannschaftName}
		</div>
		<span class="badge {selected.length === 3 ? 'bg-success' : 'bg-secondary'}"
			>{selected.length} / 3</span
		>
	</CardHeader>
	<CardBody>
		{#if mannschaftId === null && siegerPlaceholderText}
			<div class="alert alert-info py-2 px-3 mb-0 d-flex align-items-center gap-2">
				<Icon name="hourglass-split" />
				<span class="small">{siegerPlaceholderText} — {$_('schusszettel.warten_auf_sieger')}</span>
			</div>
		{:else if mitglieder.length === 0}
			<p class="text-muted mb-0">{$_('schusszettel.no_mitglieder')}</p>
		{:else}
			<div class="d-flex align-items-center gap-2 mb-3">
				<label class="text-muted small mb-0 text-nowrap" for={inputId}
					>{$_('schusszettel.nr_eingabe')}</label
				>
				<input
					id={inputId}
					type="number"
					min="1"
					class="form-control form-control-sm"
					style="width: 80px"
					bind:value={nrInput}
					onkeydown={(e) => {
						if (e.key === 'Enter') {
							onselectbynr(nrInput ?? '');
							e.preventDefault();
						}
					}}
					placeholder="#"
					disabled={selected.length >= 3}
				/>
			</div>
			<div class="d-flex flex-wrap gap-2">
				{#each mitglieder as mm (mm.id)}
					{@const selIdx = selected.findIndex((s) => s.id === mm.id)}
					{#if selIdx >= 0}
						<button class="btn btn-{color} btn-sm" onclick={() => ontoggle(mm)}>
							<span class="badge bg-white text-{color} me-1">{selIdx + 1}</span>
							{#if mm.rueckennummer !== null}<span class="me-1 fw-bold">#{mm.rueckennummer}</span
								>{/if}
							{mm.vereinsmitglied_name}
						</button>
					{:else}
						<button
							class="btn btn-outline-secondary btn-sm"
							onclick={() => ontoggle(mm)}
							disabled={selected.length >= 3}
						>
							{#if mm.rueckennummer !== null}<span class="me-1">#{mm.rueckennummer}</span>{/if}
							{mm.vereinsmitglied_name}
						</button>
					{/if}
				{/each}
			</div>
			{#if selected.length > 0}
				<div class="mt-3 border-top pt-3">
					<p class="small text-muted mb-2">Schussreihenfolge</p>
					{#each selected as mm, i (mm.id)}
						<div class="d-flex align-items-center gap-2 mb-1">
							<span class="badge bg-{color}" style="min-width:1.4rem">{i + 1}</span>
							<span class="small"
								>{#if mm.rueckennummer !== null}<span class="text-muted me-1"
										>#{mm.rueckennummer}</span
									>{/if}{mm.vereinsmitglied_name}</span
							>
							<div class="ms-auto d-flex gap-1">
								{#if i > 0}
									<button
										id="swap-up-{mm.id}"
										class="btn btn-outline-secondary btn-sm py-0 px-1"
										onclick={() => onswap(i - 1, i)}
									>
										<Icon name="arrow-up" />
									</button>
									<Tooltip target="swap-up-{mm.id}" delay={500}
										>{$_('schusszettel.nach_oben')}</Tooltip
									>
								{/if}
								{#if i < selected.length - 1}
									<button
										id="swap-down-{mm.id}"
										class="btn btn-outline-secondary btn-sm py-0 px-1"
										onclick={() => onswap(i, i + 1)}
									>
										<Icon name="arrow-down" />
									</button>
									<Tooltip target="swap-down-{mm.id}" delay={500}
										>{$_('schusszettel.nach_unten')}</Tooltip
									>
								{/if}
							</div>
						</div>
					{/each}
				</div>
			{/if}
		{/if}
	</CardBody>
</Card>
