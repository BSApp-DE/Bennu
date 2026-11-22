<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { homepageApi, type WidgetType } from '$lib/api/homepage';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
		Container,
		Button,
		Spinner,
		Card,
		CardBody,
		CardHeader,
		Icon
	} from '@sveltestrap/sveltestrap';
	import RichTextEditor from '$lib/components/RichTextEditor.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';

	// Normalisierter Typ für die Admin-Bearbeitung — alle Felder immer vorhanden
	interface EditWidget {
		id: string;
		type: WidgetType;
		title: string;
		content: string;
		count: number;
		cover_image_url: string | null;
	}

	// Titelbild-Upload/-Löschen läuft sofort gegen die API (nicht erst bei "Speichern"),
	// analog zum Logo-Upload bei Region/Verein.
	let titelbildUploading = $state<Record<string, boolean>>({});
	let titelbildDeleting = $state<Record<string, boolean>>({});
	let titelbildInputs = $state<Record<string, HTMLInputElement | null>>({});

	$effect(() => {
		if (auth.initialized && !auth.user?.is_staff) goto('/verwaltung');
	});

	let widgets = $state<EditWidget[]>([]);
	let loading = $state(true);
	let saving = $state(false);
	let editingId = $state<string | null>(null);
	let addType = $state<WidgetType | ''>('');

	// crypto.randomUUID() erfordert einen Secure Context (HTTPS oder localhost) — fehlt z.B.
	// in der CI-Pipeline, die die App unter http://app.e2e:8000 (kein HTTPS, kein localhost)
	// erreicht. Dort ist die Methode schlicht nicht vorhanden, der Aufruf wirft synchron eine
	// TypeError und das Widget-Hinzufügen bricht lautlos vor dem State-Update ab. Fallback via
	// crypto.getRandomValues(), die (anders als randomUUID()) in jedem Context verfügbar ist.
	function generateId(): string {
		if (typeof crypto !== 'undefined' && crypto.randomUUID) return crypto.randomUUID();
		const bytes = crypto.getRandomValues(new Uint8Array(16));
		bytes[6] = (bytes[6] & 0x0f) | 0x40;
		bytes[8] = (bytes[8] & 0x3f) | 0x80;
		const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
		return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
	}

	function normalize(w: Record<string, unknown>): EditWidget {
		const type = (w.type as WidgetType) ?? 'text_block';
		// Standard: 3 Einträge bei News/Berichten, 5 bei den nächsten Wettkampftagen
		const defaultCount = type === 'news' || type === 'liga_berichte' ? 3 : 5;
		return {
			id: String(w.id ?? generateId()),
			type,
			title: String(w.title ?? ''),
			content: String(w.content ?? ''),
			count: Number(w.count ?? defaultCount) || defaultCount,
			cover_image_url: (w.cover_image_url as string | null | undefined) ?? null
		};
	}

	onMount(async () => {
		try {
			const cfg = await homepageApi.getConfig();
			widgets = (cfg.widgets as unknown as Record<string, unknown>[]).map(normalize);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});

	function moveUp(idx: number) {
		if (idx === 0) return;
		const arr = [...widgets];
		[arr[idx - 1], arr[idx]] = [arr[idx], arr[idx - 1]];
		widgets = arr;
	}

	function moveDown(idx: number) {
		if (idx >= widgets.length - 1) return;
		const arr = [...widgets];
		[arr[idx], arr[idx + 1]] = [arr[idx + 1], arr[idx]];
		widgets = arr;
	}

	function deleteWidget(id: string) {
		widgets = widgets.filter((w) => w.id !== id);
		if (editingId === id) editingId = null;
	}

	async function onTitelbildSelected(e: Event, widgetId: string) {
		const file = (e.target as HTMLInputElement).files?.[0];
		if (!file) return;
		if (file.size > 2 * 1024 * 1024) {
			toasts.error($_('homepage.titelbild_error_size'));
			(e.target as HTMLInputElement).value = '';
			return;
		}
		titelbildUploading = { ...titelbildUploading, [widgetId]: true };
		try {
			const result = await homepageApi.uploadWidgetTitelbild(auth.accessToken!, widgetId, file);
			widgets = widgets.map((w) =>
				w.id === widgetId ? { ...w, cover_image_url: result.cover_image_url } : w
			);
		} catch (e) {
			toastFromError(e);
		} finally {
			titelbildUploading = { ...titelbildUploading, [widgetId]: false };
			const input = titelbildInputs[widgetId];
			if (input) input.value = '';
		}
	}

	async function removeTitelbild(widgetId: string) {
		titelbildDeleting = { ...titelbildDeleting, [widgetId]: true };
		try {
			await homepageApi.deleteWidgetTitelbild(auth.accessToken!, widgetId);
			widgets = widgets.map((w) => (w.id === widgetId ? { ...w, cover_image_url: null } : w));
		} catch (e) {
			toastFromError(e);
		} finally {
			titelbildDeleting = { ...titelbildDeleting, [widgetId]: false };
		}
	}

	function addWidget() {
		if (!addType) return;
		const w = normalize({ id: generateId(), type: addType });
		widgets = [...widgets, w];
		editingId = w.id;
		addType = '';
	}

	function isValidAnzahl(n: unknown): boolean {
		return typeof n === 'number' && Number.isInteger(n) && n >= 1 && n <= 20;
	}

	async function save() {
		const ungueltig = widgets.find(
			(w) => (w.type === 'news' || w.type === 'liga_berichte') && !isValidAnzahl(w.count)
		);
		if (ungueltig) {
			editingId = ungueltig.id;
			toasts.error($_('homepage.news_anzahl_error'));
			return;
		}
		saving = true;
		try {
			await homepageApi.updateConfig(auth.accessToken!, { widgets });
			toasts.success($_('homepage.save_success'));
		} catch (e) {
			toastFromError(e);
		} finally {
			saving = false;
		}
	}

	const TYPE_ICONS: Record<WidgetType, string> = {
		text_block: 'file-text',
		naechste_wettkampftage: 'calendar-week',
		news: 'newspaper',
		liga_berichte: 'journal-text'
	};
</script>

<svelte:head>
	<title>{$_('homepage.admin_title')} – BSApp - Bennu</title>
</svelte:head>

<Container class="py-4" xl>
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('homepage.admin_title') }
		]}
	/>

	<div class="d-flex justify-content-between align-items-start mb-4 flex-wrap gap-2">
		<div>
			<h1 class="h4 mb-0">{$_('homepage.admin_title')}</h1>
			<p class="text-muted small mb-0">{$_('homepage.admin_subtitle')}</p>
		</div>
		<Button color="success" disabled={saving} onclick={save}>
			{#if saving}<Spinner size="sm" class="me-1" />{:else}<Icon name="floppy" class="me-1" />{/if}
			{$_('homepage.save')}
		</Button>
	</div>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<!-- Widget-Liste -->
		{#if widgets.length === 0}
			<p class="text-muted text-center py-4 border rounded">{$_('homepage.no_widgets')}</p>
		{:else}
			<div class="d-flex flex-column gap-3 mb-4">
				{#each widgets as widget, idx (widget.id)}
					<Card class="border-0 shadow-sm">
						<CardHeader class="bg-transparent d-flex align-items-center gap-2 py-2">
							<Icon name={TYPE_ICONS[widget.type]} class="text-primary" />
							<span class="fw-semibold flex-grow-1">
								{widget.type === 'text_block'
									? $_('homepage.type_text_block')
									: widget.type === 'news'
										? $_('homepage.type_news')
										: widget.type === 'liga_berichte'
											? $_('homepage.type_liga_berichte')
											: $_('homepage.type_naechste_wettkampftage')}
							</span>
							{#if widget.type === 'text_block' && widget.title}
								<span class="text-muted small me-2 text-truncate" style="max-width:200px"
									>{widget.title}</span
								>
							{:else if widget.type === 'naechste_wettkampftage'}
								<span class="text-muted small me-2"
									>{widget.count} {$_('homepage.naechste_wettkampftage_count_suffix')}</span
								>
							{:else if widget.type === 'news' || widget.type === 'liga_berichte'}
								<span class="text-muted small me-2"
									>{widget.count} {$_('homepage.naechste_wettkampftage_count_suffix')}</span
								>
							{/if}
							<div class="d-flex gap-1">
								<Button
									id="widget-up-{widget.id}"
									color="outline-secondary"
									size="sm"
									disabled={idx === 0}
									onclick={() => moveUp(idx)}
									title={$_('homepage.widget_up')}
								>
									<Icon name="arrow-up" />
								</Button>
								<Button
									id="widget-down-{widget.id}"
									color="outline-secondary"
									size="sm"
									disabled={idx === widgets.length - 1}
									onclick={() => moveDown(idx)}
									title={$_('homepage.widget_down')}
								>
									<Icon name="arrow-down" />
								</Button>
								<Button
									id="widget-toggle-{widget.id}"
									color="outline-primary"
									size="sm"
									onclick={() => (editingId = editingId === widget.id ? null : widget.id)}
									title={editingId === widget.id
										? $_('homepage.widget_done')
										: $_('homepage.widget_edit_title')}
								>
									<Icon name={editingId === widget.id ? 'chevron-up' : 'pencil'} />
								</Button>
								<Button
									id="widget-delete-{widget.id}"
									color="outline-danger"
									size="sm"
									onclick={() => deleteWidget(widget.id)}
									title={$_('homepage.widget_delete_title')}
								>
									<Icon name="trash" />
								</Button>
							</div>
						</CardHeader>

						{#if editingId === widget.id}
							<CardBody class="border-top">
								{#if widget.type === 'text_block'}
									<div class="mb-3">
										<label class="form-label small fw-semibold" for="title-{widget.id}"
											>{$_('homepage.text_block_title_label')}</label
										>
										<input
											id="title-{widget.id}"
											type="text"
											class="form-control"
											bind:value={widgets[idx].title}
											placeholder={$_('homepage.text_block_title_placeholder')}
										/>
									</div>
									<div class="mb-3">
										<div class="form-label small fw-semibold">
											{$_('homepage.titelbild_label')}
										</div>
										<div class="d-flex align-items-center gap-3">
											{#if widget.cover_image_url}
												<img src={widget.cover_image_url} alt="" class="titelbild-preview" />
											{:else}
												<div class="titelbild-preview-placeholder text-secondary">
													<Icon name="image" style="font-size: 1.5rem;" />
												</div>
											{/if}
											<div class="d-flex gap-2 flex-wrap">
												<label
													class="btn btn-success btn-sm mb-0"
													class:disabled={titelbildUploading[widget.id]}
												>
													{#if titelbildUploading[widget.id]}
														<Spinner size="sm" class="me-1" />
													{:else}
														<Icon name="upload" class="me-1" />
													{/if}
													{$_('homepage.titelbild_upload')}
													<input
														type="file"
														accept="image/jpeg,image/png,image/webp,image/svg+xml,image/gif"
														class="d-none"
														bind:this={titelbildInputs[widget.id]}
														onchange={(e) => onTitelbildSelected(e, widget.id)}
													/>
												</label>
												{#if widget.cover_image_url}
													<Button
														color="danger"
														size="sm"
														disabled={titelbildDeleting[widget.id]}
														onclick={() => removeTitelbild(widget.id)}
													>
														{#if titelbildDeleting[widget.id]}
															<Spinner size="sm" class="me-1" />
														{:else}
															<Icon name="trash" class="me-1" />
														{/if}
														{$_('homepage.titelbild_delete')}
													</Button>
												{/if}
											</div>
										</div>
										<div class="text-muted small mt-1">{$_('homepage.titelbild_hint')}</div>
									</div>
									<div class="mb-2">
										<div class="form-label small fw-semibold">
											{$_('homepage.text_block_content_label')}
										</div>
										<RichTextEditor bind:value={widgets[idx].content} />
									</div>
								{:else if widget.type === 'naechste_wettkampftage'}
									<div style="max-width:180px">
										<label class="form-label small fw-semibold" for="count-{widget.id}">
											{$_('homepage.naechste_wettkampftage_count_label')}
										</label>
										<input
											id="count-{widget.id}"
											type="number"
											class="form-control"
											min="1"
											max="20"
											bind:value={widgets[idx].count}
										/>
									</div>
								{:else if widget.type === 'news' || widget.type === 'liga_berichte'}
									<div style="max-width:180px">
										<label class="form-label small fw-semibold" for="anzahl-{widget.id}">
											{$_('homepage.news_anzahl_label')}
										</label>
										<input
											id="anzahl-{widget.id}"
											type="number"
											class="form-control"
											class:is-invalid={!isValidAnzahl(widget.count)}
											min="1"
											max="20"
											step="1"
											bind:value={widgets[idx].count}
										/>
										{#if !isValidAnzahl(widget.count)}
											<div class="invalid-feedback">{$_('homepage.news_anzahl_error')}</div>
										{/if}
									</div>
								{/if}
								<div class="mt-3">
									<Button color="outline-secondary" size="sm" onclick={() => (editingId = null)}>
										<Icon name="check" class="me-1" />{$_('homepage.widget_done')}
									</Button>
								</div>
							</CardBody>
						{/if}
					</Card>
				{/each}
			</div>
		{/if}

		<!-- Widget hinzufügen -->
		<Card class="border-dashed border-secondary border-opacity-50 shadow-sm">
			<CardBody class="d-flex align-items-center gap-3 flex-wrap">
				<Icon name="plus-circle" class="text-success fs-5" />
				<select class="form-select form-select-sm" style="max-width:280px" bind:value={addType}>
					<option value="">— {$_('homepage.widget_type_select')} —</option>
					<option value="naechste_wettkampftage"
						>{$_('homepage.type_naechste_wettkampftage')}</option
					>
					<option value="news">{$_('homepage.type_news')}</option>
					<option value="liga_berichte">{$_('homepage.type_liga_berichte')}</option>
					<option value="text_block">{$_('homepage.type_text_block')}</option>
				</select>
				<Button color="success" size="sm" disabled={!addType} onclick={addWidget}>
					<Icon name="plus-lg" class="me-1" />{$_('homepage.widget_add')}
				</Button>
			</CardBody>
		</Card>
	{/if}
</Container>

<style>
	.titelbild-preview {
		width: 64px;
		height: 64px;
		object-fit: cover;
		border-radius: 0.375rem;
		flex-shrink: 0;
	}
	.titelbild-preview-placeholder {
		width: 64px;
		height: 64px;
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
		border: 1px dashed var(--bs-border-color);
		border-radius: 0.375rem;
	}
</style>
