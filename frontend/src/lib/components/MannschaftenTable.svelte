<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Button, Icon } from '@sveltestrap/sveltestrap';
	import DataTable, { type Column } from './DataTable.svelte';
	import type { Mannschaft } from '$lib/api/wettkampf';

	interface Props {
		mannschaften: Mannschaft[];
		loading: boolean;
		/** Zusätzliche Verein-Spalte anzeigen (für die vereinsübergreifende Übersicht) */
		showVerein?: boolean;
		canManage: boolean;
		canDownloadPdf: boolean;
		pageSize?: number;
		/** Default: Navigation via href auf /verwaltung/mannschaften/{id} */
		onZurMannschaft?: (m: Mannschaft) => void;
		onDownloadLizenzen: (m: Mannschaft) => void;
		onDownloadRueckennummern: (m: Mannschaft) => void;
		onDelete: (m: Mannschaft) => void;
	}

	let {
		mannschaften,
		loading,
		showVerein = false,
		canManage,
		canDownloadPdf,
		pageSize = 10,
		onZurMannschaft,
		onDownloadLizenzen,
		onDownloadRueckennummern,
		onDelete
	}: Props = $props();

	const columns = $derived.by(() => {
		const cols: Column[] = [
			{ key: 'nummer', label: $_('mannschaften.nummer'), class: 'fw-semibold' }
		];
		if (showVerein) cols.push({ key: 'verein_name', label: $_('vereine.title') });
		cols.push({ key: 'disziplin_name', label: $_('mannschaften.wettkampfklasse') });
		cols.push({
			key: 'veranstaltung',
			label: $_('mannschaften.veranstaltung'),
			render: (_value: unknown, row: unknown) =>
				(row as Mannschaft).veranstaltung_name ?? $_('mannschaften.pool')
		});
		cols.push({ key: 'mitglieder_count', label: $_('mannschaften.mitglieder') });
		return cols;
	});
</script>

{#if loading}
	<div class="text-center py-4"><span class="spinner-border spinner-border-sm"></span></div>
{:else if mannschaften.length === 0}
	<p class="text-muted text-center py-4 mb-0">{$_('mannschaften.keine')}</p>
{:else}
	<DataTable data={mannschaften} {columns} {pageSize}>
		{#snippet cell(row, key)}
			{@const m = row as Mannschaft}
			{#if key === 'disziplin_name'}
				{m.disziplin_name ?? '—'}
			{:else if key === 'veranstaltung'}
				{#if m.veranstaltung_name}
					<span class="badge bg-primary-subtle text-primary-emphasis">{m.liga_name}</span>
					<span class="ms-1 small text-muted">{m.veranstaltung_name}</span>
				{:else}
					<span class="badge bg-secondary-subtle text-secondary-emphasis"
						>{$_('mannschaften.pool')}</span
					>
				{/if}
			{:else}
				{(m as unknown as Record<string, unknown>)[key]}
			{/if}
		{/snippet}
		{#snippet actions(row)}
			{@const m = row as Mannschaft}
			<Button
				id="zur-mannschaft-{m.id}"
				color="outline-primary"
				size="sm"
				href={onZurMannschaft ? undefined : `/verwaltung/mannschaften/${m.id}`}
				onclick={onZurMannschaft ? () => onZurMannschaft(m) : undefined}
				class="me-1"
				title={$_('mannschaften.zur_mannschaft_title')}
			>
				<Icon name="people" />
			</Button>
			{#if canDownloadPdf && m.veranstaltung_id}
				<Button
					id="dl-lizenzen-{m.id}"
					color="outline-secondary"
					size="sm"
					class="me-1"
					onclick={() => onDownloadLizenzen(m)}
					title={$_('durchfuehrung.dok_lizenzen')}
				>
					<Icon name="patch-check" />
				</Button>
				<Button
					id="dl-rueckennummern-{m.id}"
					color="outline-secondary"
					size="sm"
					class="me-1"
					onclick={() => onDownloadRueckennummern(m)}
					title={$_('durchfuehrung.dok_rueckennummern')}
				>
					<Icon name="tag" />
				</Button>
			{/if}
			{#if canManage}
				<Button
					id="delete-mannschaft-{m.id}"
					color="outline-danger"
					size="sm"
					onclick={() => onDelete(m)}
					title={$_('mannschaften.confirm_delete_title')}
				>
					<Icon name="trash" />
				</Button>
			{/if}
		{/snippet}
	</DataTable>
{/if}
