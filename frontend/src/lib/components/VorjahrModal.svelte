<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { Button, Spinner, Icon, Tooltip, Input, FormGroup } from '@sveltestrap/sveltestrap';
	import type { VorjahresMannschaftenResponse, VorjahresMannschaftInfo } from '$lib/api/wettkampf';

	interface Props {
		open: boolean;
		data: VorjahresMannschaftenResponse | null;
		loading: boolean;
		freePlaces: number;
		gleichesJahr: boolean;
		onConfirm: (mannschaftIds: number[], mitSchuetzen: boolean) => void;
		onCancel: () => void;
		onToggleGleichesJahr: (value: boolean) => void;
	}

	let {
		open,
		data,
		loading,
		freePlaces,
		gleichesJahr,
		onConfirm,
		onCancel,
		onToggleGleichesJahr
	}: Props = $props();

	let selectedIds = $state<Set<number>>(new Set());
	let showAllDarueber = $state(false);
	let activeSubLigaIdx = $state(0);
	let showAllPerTab = $state<Set<number>>(new Set());
	let mitSchuetzen = $state(false);
	const PREVIEW_COUNT = 4;

	$effect(() => {
		if (open) {
			selectedIds = new Set();
			showAllDarueber = false;
			activeSubLigaIdx = 0;
			showAllPerTab = new Set();
			mitSchuetzen = false;
		}
	});

	// Vorschlagswert: "gleiches Sportjahr" umschalten setzt "Schützen mit übernehmen" mit,
	// bleibt danach aber unabhängig manuell änderbar (Effect reagiert nur auf gleichesJahr).
	$effect(() => {
		mitSchuetzen = gleichesJahr;
	});

	const selectedCount = $derived(selectedIds.size);
	const maxReached = $derived(selectedCount >= freePlaces);

	function toggle(mannschaft: VorjahresMannschaftInfo) {
		const next = new Set(selectedIds);
		if (next.has(mannschaft.mannschaft_id)) {
			next.delete(mannschaft.mannschaft_id);
		} else {
			if (next.size >= freePlaces) return;
			next.add(mannschaft.mannschaft_id);
		}
		selectedIds = next;
	}

	function handleConfirm() {
		onConfirm([...selectedIds], mitSchuetzen);
	}

	function sectionList(all: VorjahresMannschaftInfo[], showAll: boolean) {
		return showAll ? all : all.slice(0, PREVIEW_COUNT);
	}

	function toggleShowAllTab(idx: number) {
		const next = new Set(showAllPerTab);
		if (next.has(idx)) {
			next.delete(idx);
		} else {
			next.add(idx);
		}
		showAllPerTab = next;
	}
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
		<div class="modal-dialog modal-lg modal-dialog-scrollable">
			<div class="modal-content">
				<div class="modal-header">
					<h5 class="modal-title">
						<Icon name="arrow-left-right" class="me-2" />{$_('mannschaften.vorjahr_modal_title')}
					</h5>
					<button
						id="vorjahr-modal-close"
						type="button"
						class="btn-close"
						onclick={onCancel}
						aria-label={$_('common.close')}
					></button>
					<Tooltip target="vorjahr-modal-close" delay={500}>{$_('common.close')}</Tooltip>
				</div>

				<div class="modal-body">
					<FormGroup class="mb-3">
						<div class="form-check form-switch">
							<Input
								type="switch"
								id="vorjahr-gleiches-jahr-switch"
								checked={gleichesJahr}
								disabled={loading}
								label={$_('mannschaften.vorjahr_gleiches_jahr_label')}
								onchange={(e: Event) =>
									onToggleGleichesJahr((e.target as HTMLInputElement).checked)}
							/>
						</div>
					</FormGroup>

					<FormGroup class="mb-3">
						<div class="form-check form-switch">
							<Input
								type="switch"
								id="vorjahr-schuetzen-switch"
								checked={mitSchuetzen}
								disabled={loading}
								label={$_('mannschaften.vorjahr_schuetzen_label')}
								onchange={(e: Event) => (mitSchuetzen = (e.target as HTMLInputElement).checked)}
							/>
						</div>
						<div class="form-text">{$_('mannschaften.vorjahr_schuetzen_hinweis')}</div>
					</FormGroup>

					{#if loading}
						<div class="text-center py-4"><Spinner /></div>
					{:else if data}
						<!-- Kapazitätshinweis -->
						{#if maxReached}
							<div class="alert alert-warning small mb-3">
								<Icon name="exclamation-triangle" class="me-1" />
								{$_('mannschaften.vorjahr_max_reached')}
							</div>
						{/if}

						{#if !gleichesJahr}
							<!-- Sektion: Liga darüber -->
							<div class="mb-4">
								<h6 class="fw-semibold text-muted mb-2">
									<Icon name="arrow-up" class="me-1" />
									{data.liga_darueber.liga_name
										? `${$_('mannschaften.vorjahr_section_darueber')} (${data.liga_darueber.liga_name})`
										: $_('mannschaften.vorjahr_no_section')}
								</h6>
								{#if !data.liga_darueber.liga_id}
									<p class="text-muted small ms-2">{$_('mannschaften.vorjahr_no_section')}</p>
								{:else if !data.liga_darueber.veranstaltung_exists}
									<p class="text-muted small ms-2">{$_('mannschaften.vorjahr_no_veranstaltung')}</p>
								{:else if data.liga_darueber.mannschaften.length === 0}
									<p class="text-muted small ms-2">{$_('mannschaften.vorjahr_no_veranstaltung')}</p>
								{:else}
									{@const list = showAllDarueber
										? data.liga_darueber.mannschaften
										: data.liga_darueber.mannschaften.slice(-PREVIEW_COUNT)}
									<div class="list-group list-group-flush mb-2">
										{#each list as m (m.mannschaft_id)}
											{@const checked = selectedIds.has(m.mannschaft_id)}
											<label
												class="list-group-item list-group-item-action d-flex align-items-center gap-2 py-2"
												class:disabled={!checked && maxReached}
											>
												<input
													type="checkbox"
													class="form-check-input mt-0"
													{checked}
													disabled={!checked && maxReached}
													onchange={() => toggle(m)}
												/>
												<span class="badge bg-secondary me-1">{m.position}</span>
												<span>{m.verein_name}</span>
											</label>
										{/each}
									</div>
									{#if data.liga_darueber.mannschaften.length > PREVIEW_COUNT}
										<Button
											color="link"
											size="sm"
											class="p-0 ms-1"
											onclick={() => (showAllDarueber = !showAllDarueber)}
										>
											{showAllDarueber
												? $_('mannschaften.vorjahr_show_fewer')
												: $_('mannschaften.vorjahr_show_all')}
										</Button>
									{/if}
								{/if}
							</div>

							<hr class="my-3" />

							<!-- Sektion: Eigene Liga -->
							<div class="mb-4">
								<h6 class="fw-semibold text-muted mb-2">
									<Icon name="house" class="me-1" />
									{data.eigene_liga.liga_name
										? `${$_('mannschaften.vorjahr_section_eigen')} (${data.eigene_liga.liga_name})`
										: $_('mannschaften.vorjahr_section_eigen')}
								</h6>
								{#if !data.eigene_liga.veranstaltung_exists}
									<p class="text-muted small ms-2">{$_('mannschaften.vorjahr_no_veranstaltung')}</p>
								{:else if data.eigene_liga.mannschaften.length === 0}
									<p class="text-muted small ms-2">{$_('mannschaften.vorjahr_no_veranstaltung')}</p>
								{:else}
									<div class="list-group list-group-flush mb-2">
										{#each data.eigene_liga.mannschaften as m (m.mannschaft_id)}
											{@const checked = selectedIds.has(m.mannschaft_id)}
											<label
												class="list-group-item list-group-item-action d-flex align-items-center gap-2 py-2"
												class:disabled={!checked && maxReached}
											>
												<input
													type="checkbox"
													class="form-check-input mt-0"
													{checked}
													disabled={!checked && maxReached}
													onchange={() => toggle(m)}
												/>
												<span class="badge bg-secondary me-1">{m.position}</span>
												<span>{m.verein_name}</span>
											</label>
										{/each}
									</div>
								{/if}
							</div>
						{/if}

						<hr class="my-3" />

						<!-- Sektion: Liga(en) darunter -->
						<div>
							<h6 class="fw-semibold text-muted mb-2">
								<Icon name="arrow-down" class="me-1" />
								{$_('mannschaften.vorjahr_section_darunter')}
							</h6>

							{#if data.ligen_darunter.length === 0}
								<p class="text-muted small ms-2">{$_('mannschaften.vorjahr_no_section')}</p>
							{:else if data.ligen_darunter.length === 1}
								{@const sub = data.ligen_darunter[0]}
								{#if !sub.veranstaltung_exists}
									<p class="text-muted small ms-2">{$_('mannschaften.vorjahr_no_veranstaltung')}</p>
								{:else if sub.mannschaften.length === 0}
									<p class="text-muted small ms-2">{$_('mannschaften.vorjahr_no_veranstaltung')}</p>
								{:else}
									{@const list = sectionList(sub.mannschaften, showAllPerTab.has(0))}
									<div class="list-group list-group-flush mb-2">
										{#each list as m (m.mannschaft_id)}
											{@const checked = selectedIds.has(m.mannschaft_id)}
											<label
												class="list-group-item list-group-item-action d-flex align-items-center gap-2 py-2"
												class:disabled={!checked && maxReached}
											>
												<input
													type="checkbox"
													class="form-check-input mt-0"
													{checked}
													disabled={!checked && maxReached}
													onchange={() => toggle(m)}
												/>
												<span class="badge bg-secondary me-1">{m.position}</span>
												<span>{m.verein_name}</span>
											</label>
										{/each}
									</div>
									{#if sub.mannschaften.length > PREVIEW_COUNT}
										<Button
											color="link"
											size="sm"
											class="p-0 ms-1"
											onclick={() => toggleShowAllTab(0)}
										>
											{showAllPerTab.has(0)
												? $_('mannschaften.vorjahr_show_fewer')
												: $_('mannschaften.vorjahr_show_all')}
										</Button>
									{/if}
								{/if}
							{:else}
								<!-- Mehrere Unterligen: Bootstrap Tabs -->
								<ul class="nav nav-tabs mb-3">
									{#each data.ligen_darunter as sub, i}
										<li class="nav-item">
											<button
												class="nav-link"
												class:active={activeSubLigaIdx === i}
												onclick={() => (activeSubLigaIdx = i)}
											>
												{sub.liga_name}
											</button>
										</li>
									{/each}
								</ul>

								{@const activeSub = data.ligen_darunter[activeSubLigaIdx]}
								{#if !activeSub.veranstaltung_exists}
									<p class="text-muted small ms-2">{$_('mannschaften.vorjahr_no_veranstaltung')}</p>
								{:else if activeSub.mannschaften.length === 0}
									<p class="text-muted small ms-2">{$_('mannschaften.vorjahr_no_veranstaltung')}</p>
								{:else}
									{@const list = sectionList(
										activeSub.mannschaften,
										showAllPerTab.has(activeSubLigaIdx)
									)}
									<div class="list-group list-group-flush mb-2">
										{#each list as m (m.mannschaft_id)}
											{@const checked = selectedIds.has(m.mannschaft_id)}
											<label
												class="list-group-item list-group-item-action d-flex align-items-center gap-2 py-2"
												class:disabled={!checked && maxReached}
											>
												<input
													type="checkbox"
													class="form-check-input mt-0"
													{checked}
													disabled={!checked && maxReached}
													onchange={() => toggle(m)}
												/>
												<span class="badge bg-secondary me-1">{m.position}</span>
												<span>{m.verein_name}</span>
											</label>
										{/each}
									</div>
									{#if activeSub.mannschaften.length > PREVIEW_COUNT}
										<Button
											color="link"
											size="sm"
											class="p-0 ms-1"
											onclick={() => toggleShowAllTab(activeSubLigaIdx)}
										>
											{showAllPerTab.has(activeSubLigaIdx)
												? $_('mannschaften.vorjahr_show_fewer')
												: $_('mannschaften.vorjahr_show_all')}
										</Button>
									{/if}
								{/if}
							{/if}
						</div>
					{/if}
				</div>

				<div class="modal-footer justify-content-between">
					<span class="text-muted small">
						{$_('mannschaften.vorjahr_capacity', {
							values: { selected: selectedCount, free: freePlaces }
						})}
					</span>
					<div class="d-flex gap-2">
						<Button color="secondary" onclick={onCancel}>
							{$_('vereine.cancel')}
						</Button>
						<Button color="success" disabled={selectedCount === 0} onclick={handleConfirm}>
							<Icon name="check-lg" class="me-1" />{$_('mannschaften.vorjahr_uebernehmen')}
						</Button>
					</div>
				</div>
			</div>
		</div>
	</div>
{/if}
