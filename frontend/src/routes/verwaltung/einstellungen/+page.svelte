<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { einstellungen } from '$lib/stores/einstellungen.svelte';
	import { einstellungenApi, type AppSettingItem, type BulkUpdateItem } from '$lib/api/einstellungen';
	import {
		Container, Card, CardBody, CardHeader, CardFooter,
		Button, Spinner, Alert, Icon
	} from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';

	$effect(() => {
		if (auth.initialized && !auth.user?.is_staff) goto('/verwaltung');
	});

	// ── Sektions-Konfiguration ────────────────────────────────────────────────
	interface FieldDef {
		key: string;
		labelKey: string;
		type: 'text' | 'number' | 'email' | 'password';
		is_secret: boolean;
		placeholder?: string;
	}
	interface SectionDef {
		id: string;
		titleKey: string;
		hintKey: string;
		icon: string;
		fields: FieldDef[];
	}

	const SECTIONS: SectionDef[] = [
		{
			id: 'sportjahr',
			titleKey: 'einstellungen.sportjahr_section',
			hintKey: 'einstellungen.sportjahr_hint',
			icon: 'calendar3',
			fields: [
				{
					key: 'aktuelles_sportjahr',
					labelKey: 'einstellungen.aktuelles_sportjahr',
					type: 'number',
					is_secret: false,
					placeholder: String(new Date().getFullYear()),
				},
			],
		},
		{
			id: 'smtp',
			titleKey: 'einstellungen.smtp_section',
			hintKey: 'einstellungen.smtp_hint',
			icon: 'envelope',
			fields: [
				{ key: 'smtp_host', labelKey: 'einstellungen.smtp_host', type: 'text', is_secret: false, placeholder: 'smtp.beispiel.de' },
				{ key: 'smtp_port', labelKey: 'einstellungen.smtp_port', type: 'text', is_secret: false, placeholder: '587' },
				{ key: 'smtp_user', labelKey: 'einstellungen.smtp_user', type: 'text', is_secret: false },
				{ key: 'smtp_password', labelKey: 'einstellungen.smtp_password', type: 'password', is_secret: true },
				{ key: 'smtp_from', labelKey: 'einstellungen.smtp_from', type: 'email', is_secret: false, placeholder: 'noreply@beispiel.de' },
			],
		},
	];

	// ── State ─────────────────────────────────────────────────────────────────
	let dbValues = $state<Map<string, AppSettingItem>>(new Map());
	let formValues = $state<Record<string, string>>({});
	let loading = $state(true);
	let loadError = $state('');

	// Pro-Sektion: Speicherstatus
	let sectionSaving = $state<Record<string, boolean>>({});
	let sectionSuccess = $state<Record<string, boolean>>({});
	let sectionError = $state<Record<string, string>>({});

	// ── Laden ─────────────────────────────────────────────────────────────────
	async function load() {
		loading = true;
		loadError = '';
		try {
			const items = await einstellungenApi.listAll(auth.accessToken!);
			const map = new Map(items.map((i) => [i.key, i]));
			dbValues = map;
			const initial: Record<string, string> = {};
			for (const section of SECTIONS) {
				for (const field of section.fields) {
					const item = map.get(field.key);
					initial[field.key] = field.is_secret ? '' : (item?.value ?? '');
				}
			}
			formValues = initial;
		} catch {
			loadError = $_('einstellungen.error_load');
		} finally {
			loading = false;
		}
	}

	$effect(() => {
		if (auth.initialized && auth.user?.is_staff) load();
	});

	// ── NaN-sichere Konvertierung für number-Inputs ───────────────────────────
	function toSafeString(val: unknown): string {
		if (val == null) return '';
		if (typeof val === 'number') return isNaN(val) ? '' : String(val);
		return String(val);
	}

	// ── Sektion speichern ─────────────────────────────────────────────────────
	async function saveSection(e: Event, section: SectionDef) {
		e.preventDefault();
		sectionSaving[section.id] = true;
		sectionSuccess[section.id] = false;
		sectionError[section.id] = '';
		try {
			const payload: BulkUpdateItem[] = section.fields.map((f) => ({
				key: f.key,
				value: toSafeString(formValues[f.key]),
				is_secret: f.is_secret,
			}));
			const updated = await einstellungenApi.updateAll(auth.accessToken!, payload);
			// Nur betroffene Keys im Cache aktualisieren
			const updatedMap = new Map(updated.map((i) => [i.key, i]));
			dbValues = new Map([...dbValues, ...updatedMap]);
			// Secret-Felder leeren
			for (const field of section.fields) {
				if (field.is_secret) formValues[field.key] = '';
			}
			await einstellungen.load(auth.accessToken!);
			sectionSuccess[section.id] = true;
			setTimeout(() => { sectionSuccess[section.id] = false; }, 4000);
		} catch {
			sectionError[section.id] = $_('einstellungen.error_save');
		} finally {
			sectionSaving[section.id] = false;
		}
	}

	// ── Sportjahr-Anzeige ─────────────────────────────────────────────────────
	function getSaisonLabel(key: string): string | null {
		if (key !== 'aktuelles_sportjahr') return null;
		const year = Number(formValues[key]);
		if (!year || isNaN(year) || year < 1900 || year > 2100) return null;
		return `${year}/${year + 1}`;
	}
</script>

<Container class="py-4" style="max-width:640px">
	<Breadcrumb items={[
		{ label: $_('verwaltung.title'), href: '/verwaltung' },
		{ label: $_('einstellungen.title') }
	]} />
	<h1 class="h4 mb-4">{$_('einstellungen.title')}</h1>

	{#if loadError}
		<Alert color="danger">{loadError}</Alert>
	{/if}

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		{#each SECTIONS as section (section.id)}
			<form onsubmit={(e) => saveSection(e, section)}>
				<Card class="shadow-sm border-0 mb-4">
					<CardHeader class="bg-transparent fw-semibold">
						<Icon name={section.icon} class="me-2" />{$_(section.titleKey)}
					</CardHeader>
					<CardBody class="p-4">
						<p class="text-muted small mb-3">{$_(section.hintKey)}</p>
						<div class="row g-3">
							{#each section.fields as field}
								{@const item = dbValues.get(field.key)}
								{@const saisonLabel = getSaisonLabel(field.key)}
								<div class="col-12">
									<label class="form-label fw-semibold small" for={field.key}>
										{$_(field.labelKey)}
										{#if field.is_secret}
											<span class="badge bg-warning text-dark ms-2 fw-normal" style="font-size:.7rem">
												<Icon name="eye-slash-fill" class="me-1" />write-only
											</span>
										{/if}
									</label>
									<input
										id={field.key}
										type={field.type}
										class="form-control"
										bind:value={formValues[field.key]}
										placeholder={field.is_secret
											? (item?.is_set ? $_('einstellungen.secret_set') : $_('einstellungen.secret_not_set'))
											: (field.placeholder ?? '')}
									/>
									{#if saisonLabel}
										<div class="form-text fw-semibold text-primary">
											<Icon name="calendar3" class="me-1" />Saison: {saisonLabel}
										</div>
									{/if}
								</div>
							{/each}
						</div>
					</CardBody>
					<CardFooter class="bg-transparent d-flex justify-content-between align-items-center py-3">
						<div>
							{#if sectionSuccess[section.id]}
								<span class="text-success small fw-semibold">
									<Icon name="check-circle-fill" class="me-1" />{$_('einstellungen.saved')}
								</span>
							{/if}
							{#if sectionError[section.id]}
								<span class="text-danger small fw-semibold">
									<Icon name="exclamation-circle-fill" class="me-1" />{sectionError[section.id]}
								</span>
							{/if}
						</div>
						<Button type="submit" color="success" size="sm" disabled={sectionSaving[section.id]}>
							{#if sectionSaving[section.id]}
								<Spinner size="sm" class="me-1" />
							{:else}
								<Icon name="floppy" class="me-1" />
							{/if}
							{$_(sectionSaving[section.id] ? 'einstellungen.saving' : 'einstellungen.save')}
						</Button>
					</CardFooter>
				</Card>
			</form>
		{/each}
	{/if}
</Container>
