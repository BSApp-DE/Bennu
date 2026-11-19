<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Button, Spinner, Icon } from '@sveltestrap/sveltestrap';
	import type { EinsatzMitglied } from '$lib/api/wettkampf';

	interface Props {
		open: boolean;
		data: EinsatzMitglied[] | null;
		loading: boolean;
		mannschaftsOptionen: string[];
		onCancel: () => void;
	}

	let { open, data, loading, mannschaftsOptionen, onCancel }: Props = $props();

	let mannschaftFilter = $state<string>('');

	$effect(() => {
		if (open) mannschaftFilter = '';
	});

	const gefiltert = $derived.by(() => {
		if (!data) return [];
		const liste = mannschaftFilter
			? data.filter((m) => m.current_teams.includes(mannschaftFilter))
			: data;
		return [...liste].sort(
			(a, b) => a.last_name.localeCompare(b.last_name) || a.first_name.localeCompare(b.first_name)
		);
	});
</script>

{#if open}
	<!-- Backdrop -->
	<div
		class="modal-backdrop fade show"
		role="presentation"
		onclick={onCancel}
		onkeydown={(e) => e.key === 'Escape' && onCancel()}
	></div>

	<!-- Modal -->
	<div class="modal fade show d-block" tabindex="-1" role="dialog" aria-modal="true">
		<div class="modal-dialog modal-xl modal-dialog-scrollable">
			<div class="modal-content">
				<div class="modal-header">
					<h5 class="modal-title">
						<Icon name="people" class="me-2" />{$_('einsatzuebersicht.title')}
					</h5>
					<button
						id="einsatzuebersicht-modal-close"
						type="button"
						class="btn-close"
						onclick={onCancel}
						aria-label={$_('common.close')}
						title={$_('common.close')}
					></button>
				</div>

				<div class="modal-body">
					{#if loading}
						<div class="text-center py-4"><Spinner /></div>
					{:else if data}
						<div class="mb-3" style="max-width: 320px;">
							<label class="form-label small fw-semibold" for="mannschaft-filter">
								{$_('einsatzuebersicht.filter_mannschaft')}
							</label>
							<select
								id="mannschaft-filter"
								class="form-select form-select-sm"
								bind:value={mannschaftFilter}
							>
								<option value="">{$_('einsatzuebersicht.filter_alle')}</option>
								{#each mannschaftsOptionen as m (m)}
									<option value={m}>{m}</option>
								{/each}
							</select>
						</div>

						{#if gefiltert.length === 0}
							<p class="text-muted text-center py-4 mb-0">{$_('datatable.empty')}</p>
						{:else}
							{#each gefiltert as mitglied (mitglied.member_id)}
								<div class="mb-4">
									<h6 class="fw-semibold mb-2">
										{mitglied.last_name}, {mitglied.first_name}
										<span class="text-muted small ms-2">
											({mitglied.current_teams.join(', ') || '—'})
										</span>
									</h6>
									<div class="table-responsive">
										<table class="table table-sm table-striped table-hover align-middle mb-0">
											<thead class="table-light">
												<tr>
													<th>{$_('einsatzuebersicht.veranstaltung')}</th>
													<th>{$_('einsatzuebersicht.disziplin')}</th>
													<th>{$_('einsatzuebersicht.mannschaft')}</th>
													<th>{$_('einsatzuebersicht.einsaetze')}</th>
												</tr>
											</thead>
											<tbody>
												{#each mitglied.events as va (va.event_id)}
													<tr class={va.same_discipline ? '' : 'text-muted'}>
														<td>{va.label}</td>
														<td>
															{va.discipline}
															{#if !va.same_discipline}
																<Icon name="exclamation-triangle" class="ms-1" />
															{/if}
														</td>
														<td>{va.team}</td>
														<td>{va.appearances.length > 0 ? va.appearances.join(', ') : '—'}</td>
													</tr>
												{/each}
											</tbody>
										</table>
									</div>
								</div>
							{/each}
						{/if}
					{/if}
				</div>

				<div class="modal-footer">
					<Button color="secondary" onclick={onCancel}>
						{$_('vereine.cancel')}
					</Button>
				</div>
			</div>
		</div>
	</div>
{/if}
