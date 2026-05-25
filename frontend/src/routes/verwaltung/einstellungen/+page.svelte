<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { einstellungen } from '$lib/stores/einstellungen.svelte';
	import { einstellungenApi, type AppSettingItem, type BulkUpdateItem } from '$lib/api/einstellungen';
	import {
		Container, Card, CardBody, CardHeader, Button, Spinner, Alert, Icon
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
		titleKey: string;
		hintKey: string;
		icon: string;
		fields: FieldDef[];
	}

	const SECTIONS: SectionDef[] = [
		{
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
			titleKey: 'einstellungen.smtp_section',
			hintKey: 'einstellungen.smtp_hint',
			icon: 'envelope',
			fields: [
				{ key: 'smtp_host', labelKey: 'einstellungen.smtp_host', type: 'text', is_secret: false, placeholder: 'smtp.beispiel.de' },
				{ key: 'smtp_port', labelKey: 'einstellungen.smtp_port', type: 'number', is_secret: false, placeholder: '587' },
				{ key: 'smtp_user', labelKey: 'einstellungen.smtp_user', type: 'text', is_secret: false },
				{ key: 'smtp_password', labelKey: 'einstellungen.smtp_password', type: 'password', is_secret: true },
				{ key: 'smtp_from', labelKey: 'einstellungen.smtp_from', type: 'email', is_secret: false, placeholder: 'noreply@beispiel.de' },
			],
		},
	];

	// ── State ─────────────────────────────────────────────────────────────────
	/** Aktuell eingelesene DB-Werte (key → AppSettingItem) */
	let dbValues = $state<Map<string, AppSettingItem>>(new Map());
	/** Formularwerte (key → string) */
	let formValues = $state<Record<string, string>>({});

	let loading = $state(true);
	let saving = $state(false);
	let success = $state(false);
	let error = $state('');

	// ── Laden ─────────────────────────────────────────────────────────────────
	async function load() {
		loading = true;
		error = '';
		try {
			const items = await einstellungenApi.listAll(auth.accessToken!);
			const map = new Map(items.map((i) => [i.key, i]));
			dbValues = map;
			// Formularwerte mit DB-Werten vorbelegen (Secrets bleiben leer)
			const initial: Record<string, string> = {};
			for (const section of SECTIONS) {
				for (const field of section.fields) {
					const item = map.get(field.key);
					initial[field.key] = field.is_secret ? '' : (item?.value ?? '');
				}
			}
			formValues = initial;
		} catch {
			error = $_('einstellungen.error_load');
		} finally {
			loading = false;
		}
	}

	$effect(() => {
		if (auth.initialized && auth.user?.is_staff) load();
	});

	// ── Speichern ─────────────────────────────────────────────────────────────
	async function save(e: Event) {
		e.preventDefault();
		saving = true;
		success = false;
		error = '';
		try {
			const payload: BulkUpdateItem[] = SECTIONS.flatMap((s) =>
				s.fields.map((f) => ({
					key: f.key,
					value: formValues[f.key] ?? '',
					is_secret: f.is_secret,
				}))
			);
			const updated = await einstellungenApi.updateAll(auth.accessToken!, payload);
			// DB-Werte aktualisieren
			dbValues = new Map(updated.map((i) => [i.key, i]));
			// Secret-Felder nach dem Speichern leeren (Wert nie anzeigen)
			for (const section of SECTIONS) {
				for (const field of section.fields) {
					if (field.is_secret) formValues[field.key] = '';
				}
			}
			// Globalen Store synchronisieren
			await einstellungen.load(auth.accessToken!);
			success = true;
		} catch {
			error = $_('einstellungen.error_save');
		} finally {
			saving = false;
		}
	}
</script>

<Container class="py-4" style="max-width:640px">
	<Breadcrumb items={[
		{ label: $_('verwaltung.title'), href: '/verwaltung' },
		{ label: $_('einstellungen.title') }
	]} />
	<h1 class="h4 mb-4">{$_('einstellungen.title')}</h1>

	{#if error}
		<Alert color="danger" dismissible>{error}</Alert>
	{/if}
	{#if success}
		<Alert color="success" dismissible>{$_('einstellungen.saved')}</Alert>
	{/if}

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<form onsubmit={save}>
			{#each SECTIONS as section}
				<Card class="shadow-sm border-0 mb-4">
					<CardHeader class="bg-transparent fw-semibold">
						<Icon name={section.icon} class="me-2" />{$_(section.titleKey)}
					</CardHeader>
					<CardBody class="p-4">
						<p class="text-muted small mb-3">{$_(section.hintKey)}</p>
						<div class="row g-3">
							{#each section.fields as field}
								{@const item = dbValues.get(field.key)}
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
								</div>
							{/each}
						</div>
					</CardBody>
				</Card>
			{/each}

			<div class="d-flex justify-content-end">
				<Button type="submit" color="success" disabled={saving}>
					{#if saving}
						<Spinner size="sm" class="me-1" />
					{:else}
						<Icon name="floppy" class="me-1" />
					{/if}
					{$_(saving ? 'einstellungen.saving' : 'einstellungen.save')}
				</Button>
			</div>
		</form>
	{/if}
</Container>
