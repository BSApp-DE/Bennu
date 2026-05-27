<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { auth } from '$lib/stores/auth.svelte';
	import { goto } from '$app/navigation';
	import { vereineApi, type Region } from '$lib/api/vereinsverwaltung';
	import { Spinner, Alert, Button, Icon } from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';

	// Only Ligaleiter (upload_region_logo) or Admin
	const canAccess = $derived(!!(auth.user?.is_staff || auth.hasGroup('Ligaleiter')));

	$effect(() => {
		if (auth.initialized && !canAccess) goto('/verwaltung');
	});

	// ── State ─────────────────────────────────────────────────────────────────
	let regionen = $state<Region[]>([]);
	let loading = $state(true);
	let error = $state('');

	// Per-Region upload/delete state
	let uploading = $state<Record<number, boolean>>({});
	let deleting = $state<Record<number, boolean>>({});
	let logoErrors = $state<Record<number, string>>({});
	let fileInputs = $state<Record<number, HTMLInputElement | null>>({});

	// ── Load ──────────────────────────────────────────────────────────────────
	onMount(async () => {
		try {
			regionen = await vereineApi.listRegionen(auth.accessToken!);
		} catch {
			error = $_('regionen.error_load');
		} finally {
			loading = false;
		}
	});

	// ── Logo Actions ──────────────────────────────────────────────────────────
	async function onLogoFileSelected(e: Event, regionId: number) {
		const file = (e.target as HTMLInputElement).files?.[0];
		if (!file) return;
		if (file.size > 2 * 1024 * 1024) {
			logoErrors = { ...logoErrors, [regionId]: $_('regionen.logo_error_size') };
			(e.target as HTMLInputElement).value = '';
			return;
		}
		uploading = { ...uploading, [regionId]: true };
		logoErrors = { ...logoErrors, [regionId]: '' };
		try {
			const updated = await vereineApi.uploadRegionLogo(auth.accessToken!, regionId, file);
			regionen = regionen.map((r) => (r.id === regionId ? { ...r, logo_url: updated.logo_url } : r));
		} catch {
			logoErrors = { ...logoErrors, [regionId]: $_('regionen.logo_error_upload') };
		} finally {
			uploading = { ...uploading, [regionId]: false };
			const input = fileInputs[regionId];
			if (input) input.value = '';
		}
	}

	async function removeLogo(regionId: number) {
		deleting = { ...deleting, [regionId]: true };
		logoErrors = { ...logoErrors, [regionId]: '' };
		try {
			await vereineApi.deleteRegionLogo(auth.accessToken!, regionId);
			regionen = regionen.map((r) => (r.id === regionId ? { ...r, logo_url: null } : r));
		} catch {
			logoErrors = { ...logoErrors, [regionId]: $_('regionen.logo_error_delete') };
		} finally {
			deleting = { ...deleting, [regionId]: false };
		}
	}
</script>

<svelte:head>
	<title>{$_('regionen.title')} – BSApp-Liga</title>
</svelte:head>

<div class="container py-4">
	<Breadcrumb items={[
		{ label: $_('verwaltung.title'), href: '/verwaltung' },
		{ label: $_('regionen.title') }
	]} />
	<div class="mb-4">
		<h1 class="h3 mb-0">{$_('regionen.title')}</h1>
		<p class="text-muted small mb-0">{$_('regionen.subtitle')}</p>
	</div>

	{#if error}
		<Alert color="danger">{error}</Alert>
	{:else if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if regionen.length === 0}
		<p class="text-muted text-center py-5">{$_('regionen.no_regionen')}</p>
	{:else}
		<div class="row g-3">
			{#each regionen as region (region.id)}
				<div class="col-12 col-sm-6 col-md-4 col-xl-3">
					<div class="card border-0 shadow-sm h-100">
						<div class="card-body">
							<!-- Region info -->
							<div class="d-flex align-items-center gap-3 mb-3">
								{#if region.logo_url}
									<img
										src={region.logo_url}
										alt={region.region_name}
										class="region-logo"
									/>
								{:else}
									<div class="region-logo-placeholder text-secondary">
										<Icon name="geo-alt" style="font-size: 2rem;" />
									</div>
								{/if}
								<div class="flex-grow-1 overflow-hidden">
									<div class="fw-semibold region-name">{region.region_name}</div>
									{#if region.region_kuerzel}
										<div class="text-muted small">{region.region_kuerzel}</div>
									{/if}
								</div>
							</div>

							<!-- Error -->
							{#if logoErrors[region.id]}
								<Alert color="danger" class="py-1 px-2 small mb-2">{logoErrors[region.id]}</Alert>
							{/if}

							<!-- Logo actions -->
							<div class="d-flex gap-2 flex-wrap">
								<label class="btn btn-success btn-sm mb-0" class:disabled={uploading[region.id]}>
									{#if uploading[region.id]}
										<Spinner size="sm" class="me-1" />
									{:else}
										<Icon name="upload" class="me-1" />
									{/if}
									{$_('regionen.logo_upload')}
									<input
										type="file"
										accept="image/jpeg,image/png,image/webp,image/svg+xml,image/gif"
										class="d-none"
										bind:this={fileInputs[region.id]}
										onchange={(e) => onLogoFileSelected(e, region.id)}
									/>
								</label>
								{#if region.logo_url}
									<Button
										color="danger"
										size="sm"
										disabled={deleting[region.id]}
										onclick={() => removeLogo(region.id)}
									>
										{#if deleting[region.id]}
											<Spinner size="sm" class="me-1" />
										{:else}
											<Icon name="trash" class="me-1" />
										{/if}
										{$_('regionen.logo_delete')}
									</Button>
								{/if}
							</div>
							<div class="text-muted" style="font-size: 0.7rem; margin-top: 0.25rem;">
								{$_('regionen.logo_hint')}
							</div>
						</div>
					</div>
				</div>
			{/each}
		</div>
	{/if}
</div>

<style>
	.region-logo {
		width: 56px;
		height: 56px;
		object-fit: contain;
		flex-shrink: 0;
	}
	.region-logo-placeholder {
		width: 56px;
		height: 56px;
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
	}
	.region-name {
		word-break: break-word;
		overflow-wrap: break-word;
	}
</style>
