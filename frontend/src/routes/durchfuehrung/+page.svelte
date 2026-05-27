<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { wettkampfApi, type Wettkampftag } from '$lib/api/wettkampf';
	import { Container, Spinner, Alert, Button, Icon } from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';

	let wettkampftage = $state<Wettkampftag[]>([]);
	let loading = $state(true);
	let error = $state('');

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
		error = '';
		try {
			const alle = await wettkampfApi.listAlleWettkampftage(auth.accessToken!);
			wettkampftage = alle.filter((t) => t.veranstaltung_phase === 2);
		} catch {
			error = $_('durchfuehrung.error_load');
		} finally {
			loading = false;
		}
	}

	// Gruppiere nach Veranstaltung
	const grouped = $derived(() => {
		const map = new Map<number, { name: string; tage: Wettkampftag[] }>();
		for (const t of wettkampftage) {
			if (!map.has(t.veranstaltung_id)) {
				map.set(t.veranstaltung_id, { name: t.veranstaltung_name, tage: [] });
			}
			map.get(t.veranstaltung_id)!.tage.push(t);
		}
		return Array.from(map.values());
	});
</script>

<Container class="py-4" style="max-width:900px">
	<Breadcrumb items={[{ label: $_('durchfuehrung.nav') }]} />

	<h1 class="h4 mb-1">{$_('durchfuehrung.nav')}</h1>
	<p class="text-muted mb-4">{$_('durchfuehrung.overview_subtitle')}</p>

	{#if error}
		<Alert color="danger">{error}</Alert>
	{/if}

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if wettkampftage.length === 0}
		<p class="text-muted">{$_('datatable.empty')}</p>
	{:else}
		{#each grouped() as group}
			<div class="mb-4">
				<h2 class="h6 mb-2 fw-semibold">{group.name}</h2>
				<div class="table-responsive">
					<table class="table table-striped table-hover align-middle mb-0 border rounded">
						<thead class="table-light">
							<tr>
								<th style="width:70px">{$_('veranstaltungen.wettkampftag_tag')}</th>
								<th>{$_('veranstaltungen.wettkampftag_datum')}</th>
								<th>{$_('veranstaltungen.wettkampftag_ortsname')}</th>
								<th>{$_('veranstaltungen.wettkampftag_beginn')}</th>
								<th>{$_('veranstaltungen.wettkampftag_ausrichter')}</th>
								<th class="text-end">{$_('datatable.actions')}</th>
							</tr>
						</thead>
						<tbody>
							{#each group.tage as t (t.id)}
								<tr>
									<td class="fw-semibold">Tag {t.tag}</td>
									<td>{t.datum || '—'}</td>
									<td>{t.ortsname || '—'}</td>
									<td>{t.beginn || '—'}</td>
									<td class="text-muted small">{t.ausrichter_name || '—'}</td>
									<td class="text-end">
										<Button color="primary" size="sm" href="/durchfuehrung/{t.id}">
											<Icon name="play-fill" class="me-1" />{$_('durchfuehrung.nav')}
										</Button>
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			</div>
		{/each}
	{/if}
</Container>
