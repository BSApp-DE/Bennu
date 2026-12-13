<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { wettkampfApi, type Wettkampftag } from '$lib/api/wettkampf';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Container, Spinner, Button, Icon } from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';

	let wettkampftage = $state<Wettkampftag[]>([]);
	let loading = $state(true);

	const canAccess = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission('wettkampf.view_wettkampftag') ||
			auth.hasPermission('wettkampf.change_wettkampftag') ||
			auth.hasPermission('wettkampf.add_passe')
		)
	);

	onMount(async () => {
		if (!auth.initialized) return;
		await load();
	});

	$effect(() => {
		if (auth.initialized && !canAccess) goto('/');
		if (auth.initialized) load();
	});

	async function load() {
		loading = true;
		try {
			const alle = await wettkampfApi.listAlleWettkampftage(auth.accessToken!);
			wettkampftage = alle.filter((t) => t.event_phase === 2);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	function isInZeitfenster(datum: string | null): boolean {
		if (!datum) return false;
		const tagDate = new Date(datum);
		const today = new Date();
		tagDate.setHours(0, 0, 0, 0);
		today.setHours(0, 0, 0, 0);
		return Math.abs(tagDate.getTime() - today.getTime()) / 86400000 <= 1;
	}

	type MatchStatus = 'kein_spielplan' | 'offen' | 'teilweise' | 'fertig';

	function matchStatus(t: Wettkampftag): MatchStatus {
		if (t.total_matches === 0) return 'kein_spielplan';
		if (t.scored_matches === 0) return 'offen';
		if (t.scored_matches < t.total_matches) return 'teilweise';
		return 'fertig';
	}

	// Gruppiere nach Veranstaltung
	const grouped = $derived(() => {
		const map = new Map<number, { name: string; tage: Wettkampftag[] }>();
		for (const t of wettkampftage) {
			if (!map.has(t.event_id)) {
				map.set(t.event_id, { name: t.event_name, tage: [] });
			}
			map.get(t.event_id)!.tage.push(t);
		}
		return Array.from(map.values());
	});
</script>

<Container xl class="py-4">
	<Breadcrumb items={[{ label: $_('durchfuehrung.nav') }]} />

	<h1 class="h4 mb-1">{$_('durchfuehrung.nav')}</h1>
	<p class="text-muted mb-4">{$_('durchfuehrung.overview_subtitle')}</p>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if wettkampftage.length === 0}
		<p class="text-muted">{$_('datatable.empty')}</p>
	{:else}
		{#each grouped() as group}
			<div class="card mb-4">
				<div class="card-header fw-semibold">
					<Icon name="calendar-event" class="me-1" />{group.name}
				</div>
				<div class="card-body p-0">
					<div class="table-responsive">
						<table class="table table-striped table-hover align-middle mb-0">
							<thead>
								<tr>
									<th style="width:70px">{$_('veranstaltungen.wettkampftag_tag')}</th>
									<th>{$_('veranstaltungen.wettkampftag_datum')}</th>
									<th>{$_('veranstaltungen.wettkampftag_ortsname')}</th>
									<th>{$_('veranstaltungen.wettkampftag_beginn')}</th>
									<th>{$_('veranstaltungen.wettkampftag_ausrichter')}</th>
									<th>{$_('durchfuehrung.spielplan')}</th>
									<th class="text-end">{$_('datatable.actions')}</th>
								</tr>
							</thead>
							<tbody>
								{#each group.tage as t (t.id)}
									{@const status = matchStatus(t)}
									<tr>
										<td class="fw-semibold">Tag {t.day_number}</td>
										<td>{t.date || '—'}</td>
										<td>{t.location_name || '—'}</td>
										<td>{t.start_time || '—'}</td>
										<td class="text-muted small">
											{t.host_name || '—'}
											{#if t.host_id && t.host_authorized === false}
												<span class="badge bg-warning-subtle text-warning-emphasis ms-1">
													{$_('veranstaltungen.wettkampftag_durchfuehrung_ligaleiter')}
												</span>
											{/if}
										</td>
										<td>
											{#if status === 'kein_spielplan'}
												<span class="badge bg-secondary-subtle text-secondary-emphasis">
													{$_('durchfuehrung.status_kein_spielplan')}
												</span>
											{:else if status === 'offen'}
												<span class="badge bg-danger-subtle text-danger-emphasis">
													<Icon name="circle" class="me-1" style="font-size:0.6rem;" />
													{$_('durchfuehrung.status_offen')}
												</span>
											{:else if status === 'teilweise'}
												<span class="badge bg-warning-subtle text-warning-emphasis">
													<Icon name="circle-half" class="me-1" style="font-size:0.6rem;" />
													{$_('durchfuehrung.status_teilweise', {
														values: { done: t.scored_matches / 2, total: t.total_matches / 2 }
													})}
												</span>
											{:else}
												<span class="badge bg-success-subtle text-success-emphasis">
													<Icon name="check-circle-fill" class="me-1" style="font-size:0.6rem;" />
													{$_('durchfuehrung.status_fertig')}
												</span>
											{/if}
										</td>
										<td class="text-end">
											{#if auth.user?.is_staff || auth.hasPermission('wettkampf.change_wettkampftag') || !auth.hasPermission('wettkampf.run_wettkampftag') || (t.total_matches > 0 && isInZeitfenster(t.date))}
												<Button color="primary" size="sm" href="/durchfuehrung/{t.id}">
													<Icon name="play-fill" class="me-1" />{$_('durchfuehrung.nav')}
												</Button>
											{:else if auth.hasPermission('wettkampf.run_wettkampftag') && t.total_matches > 0}
												<span class="text-muted small">Außerhalb Zeitfenster</span>
											{/if}
										</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				</div>
			</div>
		{/each}
	{/if}
</Container>
