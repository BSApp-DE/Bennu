<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { einstellungen } from '$lib/stores/einstellungen.svelte';
	import {
		wettkampfApi,
		type Mannschaft,
		type Veranstaltung,
		type Disziplin
	} from '$lib/api/wettkampf';
	import { vereineApi, type Verein } from '$lib/api/vereinsverwaltung';
	import type { DokumentTyp } from '$lib/api/druckvorlagen';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import {
		Container,
		Card,
		CardHeader,
		CardBody,
		Button,
		Spinner,
		Icon
	} from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import MannschaftenTable from '$lib/components/MannschaftenTable.svelte';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import DruckModal from '$lib/components/DruckModal.svelte';

	let sportjahr = $state(einstellungen.aktuellesSportjahr);
	let vereine = $state<Verein[]>([]);
	let selectedVereinId = $state<number | null>(null);
	let veranstaltungen = $state<Veranstaltung[]>([]);
	let selectedVeranstaltungId = $state<number | null | 'pool'>(null);
	const poolSelected = $derived(selectedVeranstaltungId === 'pool');
	let mannschaften = $state<Mannschaft[]>([]);
	let mannschaftenLoading = $state(false);
	let creatingMannschaft = $state(false);
	let deleteMannschaftTarget = $state<Mannschaft | null>(null);
	let deletingMannschaft = $state(false);
	let druckModalMannschaft = $state<{ id: number; dokumentTyp: DokumentTyp } | null>(null);
	let initializing = $state(true);
	let disziplinen = $state<Disziplin[]>([]);
	let neueMannschaftDisziplinId = $state<number | null>(null);

	// Positiver Check auf die Rollen, die diese Seite tatsächlich brauchen (Sportleiter,
	// Ligaleiter, Admin) — statt eines negativen Ausrichter-Ausschlusses. Issue #33 wollte
	// reine Ausrichter ausschließen (die zwar wettkampf.view_mannschaft besitzen, die Seite
	// aber nicht brauchen); der ursprüngliche `!hasGroup('Ausrichter')`-Ansatz schloss dabei
	// fälschlich auch Doppelrollen-Nutzer (Sportleiter + Ausrichter) mit aus (Issue #61).
	// Muss identisch zur Kachel-Sichtbarkeit in verwaltung/+page.svelte bleiben, sonst
	// Inkonsistenz zwischen sichtbarer Kachel und Redirect beim Direktzugriff.
	const canAccessPage = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission('vereinsverwaltung.manage_own_verein') || // Sportleiter
			auth.hasPermission('wettkampf.change_liga') // Ligaleiter
		)
	);
	const canManageMannschaften = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.add_mannschaft'))
	);
	const canDownloadMannschaftPdf = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_mannschaft'))
	);
	// Vereinsfilter für Admin/Ligaleiter immer sichtbar, für Sportleiter nur bei >1 Verein
	// (Backend liefert über vereineApi.listVereine bereits nur die eigenen Vereine).
	const showVereinFilter = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga')) || vereine.length > 1
	);

	$effect(() => {
		if (auth.initialized && !canAccessPage) goto('/verwaltung');
	});

	onMount(async () => {
		if (!auth.initialized) return;
		await loadStammdaten();
	});

	$effect(() => {
		if (auth.initialized && initializing) loadStammdaten();
	});

	async function loadStammdaten() {
		try {
			vereine = await vereineApi.listVereine(auth.accessToken!);
			// Sportleiter mit genau einem Verein: Filter fix auf diesen Verein, kein Dropdown nötig.
			if (
				vereine.length === 1 &&
				!auth.user?.is_staff &&
				!auth.hasPermission('wettkampf.change_liga')
			) {
				selectedVereinId = vereine[0].id;
			}
			disziplinen = await wettkampfApi.listDisziplinen(auth.accessToken!);
			neueMannschaftDisziplinId =
				(disziplinen.find((d) => d.name === 'Recurve') ?? disziplinen[0])?.id ?? null;
			await loadVeranstaltungen();
		} catch (e) {
			toastFromError(e);
		} finally {
			initializing = false;
		}
	}

	async function loadVeranstaltungen() {
		try {
			veranstaltungen = await wettkampfApi.listVeranstaltungen(auth.accessToken!, sportjahr, true);
		} catch (e) {
			toastFromError(e);
		}
	}

	async function loadMannschaften() {
		mannschaftenLoading = true;
		try {
			mannschaften = await wettkampfApi.listMannschaften(auth.accessToken!, {
				club_id: selectedVereinId ?? undefined,
				sport_year: sportjahr,
				...(poolSelected
					? { pool: true }
					: { event_id: (selectedVeranstaltungId as number | null) ?? undefined })
			});
		} catch (e) {
			toastFromError(e);
		} finally {
			mannschaftenLoading = false;
		}
	}

	// Neu laden bei Sportjahr-Wechsel (auch die Veranstaltungsliste hängt am Sportjahr)
	$effect(() => {
		sportjahr;
		if (auth.initialized && !initializing) {
			selectedVeranstaltungId = null;
			loadVeranstaltungen();
		}
	});

	// Neu laden bei jeder Filteränderung
	$effect(() => {
		sportjahr;
		selectedVereinId;
		selectedVeranstaltungId;
		if (auth.initialized && !initializing) loadMannschaften();
	});

	async function createMannschaft() {
		if (!selectedVereinId || !neueMannschaftDisziplinId) return;
		creatingMannschaft = true;
		try {
			await wettkampfApi.createMannschaft(auth.accessToken!, {
				club_id: selectedVereinId,
				sport_year: einstellungen.aktuellesSportjahr,
				discipline_id: neueMannschaftDisziplinId
			});
			await loadMannschaften();
		} catch (e) {
			toastFromError(e);
		} finally {
			creatingMannschaft = false;
		}
	}

	async function confirmDeleteMannschaft() {
		if (!deleteMannschaftTarget) return;
		deletingMannschaft = true;
		try {
			await wettkampfApi.deleteMannschaft(auth.accessToken!, deleteMannschaftTarget.id);
			deleteMannschaftTarget = null;
			await loadMannschaften();
		} catch (e) {
			toastFromError(e);
			deleteMannschaftTarget = null;
		} finally {
			deletingMannschaft = false;
		}
	}
</script>

<Container class="py-4" xl>
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('mannschaften_uebersicht.title') }
		]}
	/>

	<Card>
		<CardHeader class="d-flex justify-content-between align-items-center flex-wrap gap-2">
			<span class="fw-semibold"
				><Icon name="people-fill" class="me-1" />{$_('mannschaften_uebersicht.title')}</span
			>
			{#if canManageMannschaften && selectedVereinId !== null}
				<div class="d-flex align-items-center gap-2">
					<select
						class="form-select form-select-sm"
						style="width:auto"
						aria-label={$_('mannschaften.wettkampfklasse')}
						bind:value={neueMannschaftDisziplinId}
					>
						{#each disziplinen as d (d.id)}
							<option value={d.id}>{d.name}</option>
						{/each}
					</select>
					<Button
						color="success"
						size="sm"
						onclick={createMannschaft}
						disabled={creatingMannschaft || !neueMannschaftDisziplinId}
					>
						{#if creatingMannschaft}<Spinner size="sm" class="me-1" />{:else}<Icon
								name="plus-lg"
								class="me-1"
							/>{/if}
						{$_('mannschaften.new')}
					</Button>
				</div>
			{/if}
		</CardHeader>
		<CardBody>
			<p class="text-muted small mb-3">{$_('mannschaften_uebersicht.subtitle')}</p>

			<div class="row g-3 mb-3">
				<div class="col-sm-4 col-md-3">
					<label class="form-label small mb-1" for="filter-sportjahr"
						>{$_('mannschaften_uebersicht.filter_sportjahr')}</label
					>
					<select id="filter-sportjahr" class="form-select form-select-sm" bind:value={sportjahr}>
						{#each Array.from({ length: 5 }, (_, i) => einstellungen.aktuellesSportjahr - i) as y (y)}
							<option value={y}>{y}</option>
						{/each}
					</select>
				</div>
				{#if showVereinFilter}
					<div class="col-sm-4 col-md-3">
						<label class="form-label small mb-1" for="filter-verein"
							>{$_('mannschaften_uebersicht.filter_verein')}</label
						>
						<select
							id="filter-verein"
							class="form-select form-select-sm"
							bind:value={selectedVereinId}
						>
							<option value={null}>{$_('mannschaften_uebersicht.filter_alle_vereine')}</option>
							{#each vereine as v (v.id)}
								<option value={v.id}>{v.name}</option>
							{/each}
						</select>
					</div>
				{/if}
				<div class="col-sm-4 col-md-3">
					<label class="form-label small mb-1" for="filter-veranstaltung"
						>{$_('mannschaften_uebersicht.filter_veranstaltung')}</label
					>
					<select
						id="filter-veranstaltung"
						class="form-select form-select-sm"
						value={selectedVeranstaltungId ?? ''}
						onchange={(e) => {
							const v = (e.target as HTMLSelectElement).value;
							selectedVeranstaltungId = v === '' ? null : v === 'pool' ? 'pool' : Number(v);
						}}
					>
						<option value="">{$_('mannschaften_uebersicht.filter_alle_veranstaltungen')}</option>
						<option value="pool">{$_('mannschaften_uebersicht.filter_pool')}</option>
						{#each veranstaltungen as v (v.id)}
							<option value={v.id}>{v.name}</option>
						{/each}
					</select>
				</div>
			</div>

			<MannschaftenTable
				{mannschaften}
				loading={mannschaftenLoading}
				showVerein={selectedVereinId === null}
				canManage={canManageMannschaften}
				canDownloadPdf={canDownloadMannschaftPdf}
				onDownloadLizenzen={(m) => (druckModalMannschaft = { id: m.id, dokumentTyp: 'lizenzen' })}
				onDownloadRueckennummern={(m) =>
					(druckModalMannschaft = { id: m.id, dokumentTyp: 'rueckennummern' })}
				onDelete={(m) => (deleteMannschaftTarget = m)}
			/>
		</CardBody>
	</Card>
</Container>

<ConfirmModal
	open={deleteMannschaftTarget !== null}
	title={$_('mannschaften.confirm_delete_title')}
	message={$_('mannschaften.confirm_delete', {
		values: { nummer: deleteMannschaftTarget?.number ?? '' }
	})}
	loading={deletingMannschaft}
	onConfirm={confirmDeleteMannschaft}
	onCancel={() => (deleteMannschaftTarget = null)}
/>

{#if druckModalMannschaft !== null}
	<DruckModal
		open={true}
		dokumentTyp={druckModalMannschaft.dokumentTyp}
		scope={{ type: 'mannschaft', id: druckModalMannschaft.id }}
		filename="{druckModalMannschaft.dokumentTyp}.pdf"
		onClose={() => (druckModalMannschaft = null)}
	/>
{/if}
