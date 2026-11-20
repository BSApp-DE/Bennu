<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { auth } from '$lib/stores/auth.svelte';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import {
		wettkampfApi,
		type LineupCompareOut,
		type Mannschaft,
		type Mannschaftsmitglied
	} from '$lib/api/wettkampf';
	import {
		Alert,
		Badge,
		Button,
		Card,
		CardBody,
		Col,
		Icon,
		Label,
		Progress,
		Row,
		Spinner
	} from '@sveltestrap/sveltestrap';

	interface Props {
		teamId: number;
		eventId: number | null;
		members: Mannschaftsmitglied[];
	}
	let { teamId, eventId, members }: Props = $props();

	const MAX_VARIANTS = 3;
	let variants = $state<(number | null)[][]>([[null, null, null]]);
	let opponentId = $state<number | null>(null);
	let opponents = $state<Mannschaft[]>([]);
	let result = $state<LineupCompareOut | null>(null);
	let loading = $state(false);

	const complete = $derived(
		variants.every((v) => v.every((id) => id !== null) && new Set(v).size === 3)
	);

	onMount(async () => {
		if (!eventId || !auth.accessToken) return;
		try {
			const all = await wettkampfApi.listMannschaften(auth.accessToken, { event_id: eventId });
			opponents = all.filter((m) => m.id !== teamId);
		} catch (e) {
			toastFromError(e);
		}
	});

	function fmt(n: number) {
		return n.toLocaleString('de-DE', { maximumFractionDigits: 1 });
	}

	function addVariant() {
		if (variants.length < MAX_VARIANTS) variants.push([null, null, null]);
		result = null;
	}

	function pick(i: number, slot: number, value: string) {
		variants[i][slot] = value === '' ? null : Number(value);
		result = null;
	}

	function removeVariant(i: number) {
		variants.splice(i, 1);
		result = null;
	}

	/** Schützen, die in dieser Variante schon an anderer Stelle gewählt sind, nicht doppelt anbieten. */
	function options(variant: (number | null)[], slot: number) {
		return members.filter((m) => variant[slot] === m.id || !variant.includes(m.id));
	}

	async function compare() {
		if (!complete || !auth.accessToken) return;
		loading = true;
		try {
			result = await wettkampfApi.compareLineups(auth.accessToken, teamId, {
				opponent_id: opponentId,
				variants: variants.map((v) => v.map(Number))
			});
		} catch (e) {
			result = null;
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	const basisKey = {
		shooters: 'lineup.basis_shooters',
		season: 'lineup.basis_season',
		mixed: 'lineup.basis_mixed'
	} as const;
</script>

<p class="text-muted small">{$_('lineup.intro')}</p>

<div class="mb-3" style="max-width: 24rem;">
	<Label for="lineup-opponent">{$_('lineup.opponent')}</Label>
	<select
		class="form-select"
		id="lineup-opponent"
		onchange={(e) => {
			opponentId = e.currentTarget.value === '' ? null : Number(e.currentTarget.value);
			result = null;
		}}
		disabled={!eventId}
	>
		<option value="" selected={opponentId === null}>{$_('lineup.no_opponent')}</option>
		{#each opponents as o (o.id)}
			<option value={o.id} selected={opponentId === o.id}>{o.club_name} {o.number}</option>
		{/each}
	</select>
</div>

<Row class="g-3">
	{#each variants as variant, i (i)}
		{@const res = result?.variants[i]}
		<Col md={4}>
			<Card
				class="h-100 {result?.best_variant === i && result.variants.length > 1
					? 'border-success'
					: ''}"
			>
				<CardBody>
					<div class="d-flex justify-content-between align-items-center mb-2">
						<strong>{$_('lineup.variant', { values: { n: i + 1 } })}</strong>
						{#if result?.best_variant === i && result.variants.length > 1}
							<Badge color="success">{$_('lineup.best')}</Badge>
						{/if}
						{#if variants.length > 1}
							<Button
								size="sm"
								color="secondary"
								outline
								aria-label={$_('lineup.remove_variant')}
								on:click={() => removeVariant(i)}><Icon name="x-lg" /></Button
							>
						{/if}
					</div>
					{#each [0, 1, 2] as slot (slot)}
						<select
							class="form-select mb-2"
							aria-label={$_('lineup.shooter', { values: { n: slot + 1 } })}
							onchange={(e) => pick(i, slot, e.currentTarget.value)}
						>
							<option value="" selected={variant[slot] === null}>{$_('lineup.choose')}</option>
							{#each options(variant, slot) as m (m.id)}
								<option value={m.id} selected={variant[slot] === m.id}>{m.member_name}</option>
							{/each}
						</select>
					{/each}

					{#if res}
						<hr />
						<div class="small text-muted">{$_('lineup.set_sum')}</div>
						<div class="fw-semibold mb-2">
							{$_('lineup.set_sum_value', {
								values: { mean: fmt(res.set_average), std: fmt(res.set_std_dev) }
							})}
						</div>
						{#if res.chances}
							<div class="small text-muted">{$_('lineup.chances_label')}</div>
							<div
								role="img"
								aria-label={$_('lineup.chart_label', {
									values: {
										win: fmt(res.chances.win),
										draw: fmt(res.chances.draw),
										loss: fmt(res.chances.loss)
									}
								})}
							>
								<Progress multi style="height: 1.5rem;">
									{#if res.chances.win > 0}
										<Progress bar color="success" value={res.chances.win}
											>{fmt(res.chances.win)} %</Progress
										>
									{/if}
									{#if res.chances.draw > 0}
										<Progress bar color="secondary" value={res.chances.draw}
											>{fmt(res.chances.draw)} %</Progress
										>
									{/if}
									{#if res.chances.loss > 0}
										<Progress bar color="danger" value={res.chances.loss}
											>{fmt(res.chances.loss)} %</Progress
										>
									{/if}
								</Progress>
							</div>
							<div class="small mt-1">
								{$_('lineup.win')}
								{fmt(res.chances.win)} % · {$_('lineup.draw')}
								{fmt(res.chances.draw)} % · {$_('lineup.loss')}
								{fmt(res.chances.loss)} %
							</div>
							{#if res.expected_set_points}
								<div class="small text-muted mt-2">{$_('lineup.expected_points')}</div>
								<div class="fw-semibold">
									{fmt(res.expected_set_points.team)} : {fmt(res.expected_set_points.opponent)}
								</div>
							{/if}
						{/if}
						<div class="small text-muted mt-2">{$_(basisKey[res.data_basis])}</div>
					{/if}
				</CardBody>
			</Card>
		</Col>
	{/each}
</Row>

{#if result && result.opponent_enough_data === false}
	<Alert color="info" class="mt-3 mb-0">{$_('lineup.opponent_no_data')}</Alert>
{/if}

<div class="d-flex flex-wrap gap-2 mt-3">
	{#if variants.length < MAX_VARIANTS}
		<Button color="secondary" outline on:click={addVariant}>
			<Icon name="plus-lg" />
			{$_('lineup.add_variant')}
		</Button>
	{/if}
	<Button color="primary" disabled={!complete || loading} on:click={compare}>
		{#if loading}<Spinner size="sm" />{:else}<Icon name="bar-chart" />{/if}
		{$_('lineup.compare')}
	</Button>
</div>
{#if !complete}
	<div class="small text-muted mt-2">{$_('lineup.need_complete')}</div>
{/if}
<p class="small text-muted mt-3 mb-0">{$_('lineup.estimate_note')}</p>
