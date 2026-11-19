<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { SvelteSet } from 'svelte/reactivity';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import {
		nachrichtenApi,
		type EmpfaengerOption,
		type EmpfaengerRolle
	} from '$lib/api/nachrichten';
	import { wettkampfApi, type Veranstaltung } from '$lib/api/wettkampf';
	import { APIError } from '$lib/api/client';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
		Container,
		Card,
		CardBody,
		Form,
		FormGroup,
		Label,
		Button,
		Spinner,
		Icon,
		Alert
	} from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import FormField from '$lib/components/FormField.svelte';
	import RichTextEditor from '$lib/components/RichTextEditor.svelte';

	// Ligaleiter UND Admin dürfen broadcasten (Issue #132 — Backend erlaubt Staff bereits, s.
	// create_broadcast) und Mehrfachempfänger nutzen (Issue #122).
	const canBroadcast = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga'))
	);
	const canMultiRecipient = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga'))
	);

	$effect(() => {
		if (auth.initialized && !auth.isAuthenticated) goto('/login');
	});

	let loading = $state(true);
	let empfaengerOptionen = $state<EmpfaengerOption[]>([]);
	let veranstaltungen = $state<Veranstaltung[]>([]);

	let modus = $state<'einzel' | 'broadcast'>('einzel');
	let empfaengerId = $state<number | 'admins' | ''>('');
	let empfaengerChips = $state<EmpfaengerOption[]>([]);
	let presetLeer = $state(false);
	let veranstaltungId = $state<number | ''>('');
	let betreff = $state('');
	let text = $state('');
	let sending = $state(false);
	let fehler = $state('');

	onMount(async () => {
		if (!auth.initialized) return;
		await load();
	});

	$effect(() => {
		if (auth.initialized && auth.isAuthenticated && loading) load();
	});

	async function load() {
		loading = true;
		try {
			const [optionen, veranstaltungenListe] = await Promise.all([
				nachrichtenApi.empfaengerOptionen(auth.accessToken!),
				canBroadcast
					? wettkampfApi.listVeranstaltungen(auth.accessToken!)
					: Promise.resolve([] as Veranstaltung[])
			]);
			empfaengerOptionen = optionen;
			veranstaltungen = veranstaltungenListe;

			if (canMultiRecipient) {
				await applyPresetFromUrl();
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	// Query-Params sind nur ein UI-Hinweis (von den Kontext-Buttons auf Vereins-/
	// Veranstaltungs-Detailseite gesetzt) — die tatsächliche Empfängerliste kommt immer vom
	// Backend, nie direkt aus der URL.
	async function applyPresetFromUrl() {
		const params = $page.url.searchParams;
		const vereinId = params.get('verein_id');
		const rolle = params.get('empfaengerrolle');
		if (vereinId && (rolle === 'sportleiter' || rolle === 'ausrichter')) {
			const resolved = await nachrichtenApi.vereinEmpfaenger(
				auth.accessToken!,
				Number(vereinId),
				rolle
			);
			empfaengerChips = resolved;
			presetLeer = resolved.length === 0;
		}

		const veranstaltungParam = params.get('veranstaltung_id');
		if (params.get('modus') === 'broadcast' && veranstaltungParam) {
			modus = 'broadcast';
			veranstaltungId = Number(veranstaltungParam);
		}
	}

	// value+onchange statt bind:value: happy-dom unterstützt :checked für <option> nicht,
	// wodurch Sveltes bind:value-Select-Mechanismus im Test immer auf die erste Option
	// zurückfällt (siehe PublicFinalBaum.svelte für dasselbe bestehende Muster).
	function onEmpfaengerChange(e: Event) {
		const raw = (e.currentTarget as HTMLSelectElement).value;
		empfaengerId = raw === '' ? '' : raw === 'admins' ? 'admins' : Number(raw);
	}

	function onVeranstaltungChange(e: Event) {
		const raw = (e.currentTarget as HTMLSelectElement).value;
		veranstaltungId = raw === '' ? '' : Number(raw);
	}

	function addChip(e: Event) {
		const raw = (e.currentTarget as HTMLSelectElement).value;
		(e.currentTarget as HTMLSelectElement).value = '';
		if (!raw) return;
		const id = Number(raw);
		if (empfaengerChips.some((c) => c.id === id)) return;
		const option = empfaengerOptionen.find((o) => o.id === id);
		if (option) empfaengerChips = [...empfaengerChips, option];
	}

	function removeChip(id: number) {
		empfaengerChips = empfaengerChips.filter((c) => c.id !== id);
	}

	// Issue #144 — Verein bzw. Ligaleiter-Rolle in Klammern anzeigen, damit Empfänger mit
	// gleichlautendem Username zugeordnet werden können.
	function empfaengerLabel(o: EmpfaengerOption): string {
		if (o.role === 'ligaleiter') return `${o.username} (${$_('nachrichten.rolle_ligaleiter')})`;
		if (o.clubs && o.clubs.length > 0) return `${o.username} (${o.clubs.join(', ')})`;
		return o.username;
	}

	// Issue #144 — Rollenfilter für die Empfänger-hinzufügen-Auswahl (Mehrfachempfänger). Leere
	// Auswahl = kein Filter (alle Rollen). Bereits hinzugefügte Chips sind davon unberührt, da
	// der Filter nur die Auswahl-Liste einschränkt, nicht empfaengerChips selbst.
	const ALLE_ROLLEN: EmpfaengerRolle[] = ['ligaleiter', 'ausrichter', 'sportleiter'];
	let aktiveRollenFilter = new SvelteSet<EmpfaengerRolle>();

	function toggleRollenFilter(rolle: EmpfaengerRolle) {
		if (aktiveRollenFilter.has(rolle)) {
			aktiveRollenFilter.delete(rolle);
		} else {
			aktiveRollenFilter.add(rolle);
		}
	}

	function matchtRollenFilter(o: EmpfaengerOption): boolean {
		if (aktiveRollenFilter.size === 0) return true;
		return !!o.role && aktiveRollenFilter.has(o.role);
	}

	const rollenImAngebot = $derived(
		new Set(empfaengerOptionen.map((o) => o.role).filter((r): r is EmpfaengerRolle => !!r))
	);

	const chipAuswahlOptionen = $derived(
		empfaengerOptionen.filter(
			(o) => !empfaengerChips.some((c) => c.id === o.id) && matchtRollenFilter(o)
		)
	);

	const canSend = $derived(
		!!betreff.trim() &&
			!!text.trim() &&
			(modus === 'broadcast'
				? veranstaltungId !== ''
				: canMultiRecipient
					? empfaengerChips.length > 0
					: empfaengerId !== '')
	);

	async function senden(e: Event) {
		e.preventDefault();
		if (!canSend) return;
		sending = true;
		fehler = '';
		try {
			if (modus === 'broadcast') {
				const result = await nachrichtenApi.broadcast(auth.accessToken!, {
					event_id: veranstaltungId as number,
					subject: betreff,
					text
				});
				toasts.success(
					$_('nachrichten.broadcast_gesendet_toast', { values: { anzahl: result.count } })
				);
			} else if (canMultiRecipient) {
				await nachrichtenApi.create(auth.accessToken!, {
					recipient_ids: empfaengerChips.map((c) => c.id),
					subject: betreff,
					text
				});
				toasts.success($_('nachrichten.gesendet_toast'));
			} else {
				await nachrichtenApi.create(auth.accessToken!, {
					recipient_id: empfaengerId as number | 'admins',
					subject: betreff,
					text
				});
				toasts.success($_('nachrichten.gesendet_toast'));
			}
			goto('/nachrichten');
		} catch (e) {
			if (e instanceof APIError && e.status === 403) {
				fehler = $_('nachrichten.error_forbidden');
			} else {
				toastFromError(e);
			}
		} finally {
			sending = false;
		}
	}
</script>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('nachrichten.title'), href: '/nachrichten' },
			{ label: $_('nachrichten.neu') }
		]}
	/>

	<Card class="shadow-sm border-0">
		<CardBody class="p-4">
			{#if loading}
				<div class="text-center py-5"><Spinner /></div>
			{:else}
				{#if fehler}
					<Alert color="danger">{fehler}</Alert>
				{/if}

				{#if canBroadcast}
					<div class="btn-group mb-4" role="group">
						<Button
							color={modus === 'einzel' ? 'primary' : 'outline-primary'}
							onclick={() => (modus = 'einzel')}
						>
							<Icon name="envelope" class="me-1" />{$_('nachrichten.neu')}
						</Button>
						<Button
							color={modus === 'broadcast' ? 'primary' : 'outline-primary'}
							onclick={() => (modus = 'broadcast')}
						>
							<Icon name="megaphone" class="me-1" />{$_('nachrichten.broadcast_toggle')}
						</Button>
					</div>
				{/if}

				<Form onsubmit={senden}>
					{#if modus === 'einzel'}
						{#if canMultiRecipient}
							<FormGroup>
								<Label for="empfaenger-hinzufuegen">{$_('nachrichten.empfaenger')}</Label>
								{#if rollenImAngebot.size > 1}
									<div class="btn-group btn-group-sm mb-2 d-block" role="group">
										{#each ALLE_ROLLEN as rolle (rolle)}
											{#if rollenImAngebot.has(rolle)}
												<Button
													type="button"
													size="sm"
													color={aktiveRollenFilter.has(rolle) ? 'primary' : 'outline-primary'}
													onclick={() => toggleRollenFilter(rolle)}
												>
													{$_(`nachrichten.rolle_${rolle}`)}
												</Button>
											{/if}
										{/each}
									</div>
								{/if}
								{#if presetLeer}
									<Alert color="info" class="py-2 small">{$_('nachrichten.preset_leer')}</Alert>
								{/if}
								{#if empfaengerChips.length > 0}
									<div class="d-flex flex-wrap gap-2 mb-2">
										{#each empfaengerChips as chip (chip.id)}
											<span
												class="badge bg-primary-subtle text-primary-emphasis d-flex align-items-center gap-1 py-2 px-2"
											>
												{empfaengerLabel(chip)}
												<button
													type="button"
													class="btn-close btn-close-sm"
													style="font-size: 0.6rem;"
													aria-label={$_('nachrichten.empfaenger_entfernen', {
														values: { username: chip.username }
													})}
													onclick={() => removeChip(chip.id)}
												></button>
											</span>
										{/each}
									</div>
								{/if}
								<select id="empfaenger-hinzufuegen" class="form-select" value="" onchange={addChip}>
									<option value="">{$_('nachrichten.empfaenger_hinzufuegen_waehlen')}</option>
									{#each chipAuswahlOptionen as o (o.id)}
										<option value={o.id}>{empfaengerLabel(o)}</option>
									{/each}
								</select>
							</FormGroup>
						{:else}
							<FormGroup>
								<Label for="empfaenger">{$_('nachrichten.empfaenger')}</Label>
								<select
									id="empfaenger"
									class="form-select"
									value={empfaengerId}
									onchange={onEmpfaengerChange}
									required
								>
									<option value="" disabled>{$_('nachrichten.empfaenger_waehlen')}</option>
									{#each empfaengerOptionen as o (o.id)}
										<option value={o.id}>{empfaengerLabel(o)}</option>
									{/each}
									<option value="admins">{$_('nachrichten.an_admins')}</option>
								</select>
							</FormGroup>
						{/if}
					{:else}
						<FormGroup>
							<Label for="veranstaltung">{$_('nachrichten.veranstaltung')}</Label>
							<select
								id="veranstaltung"
								class="form-select"
								value={veranstaltungId}
								onchange={onVeranstaltungChange}
								required
							>
								<option value="" disabled>{$_('nachrichten.veranstaltung_waehlen')}</option>
								{#each veranstaltungen as v (v.id)}
									<option value={v.id}>{v.name} ({v.league_name})</option>
								{/each}
							</select>
						</FormGroup>
					{/if}

					<FormField
						id="betreff"
						label={$_('nachrichten.betreff')}
						bind:value={betreff}
						required
						icon="chat-left-text"
					/>

					<FormGroup>
						<Label>{$_('nachrichten.text')}</Label>
						<RichTextEditor bind:value={text} />
					</FormGroup>

					<div class="d-flex gap-2 mt-4">
						<Button type="submit" color="success" disabled={!canSend || sending}>
							{#if sending}
								<Spinner size="sm" class="me-1" />
							{:else}
								<Icon name="send" class="me-1" />
							{/if}
							{$_('nachrichten.senden')}
						</Button>
						<Button color="secondary" href="/nachrichten">
							<Icon name="x-lg" class="me-1" />{$_('nachrichten.abbrechen')}
						</Button>
					</div>
				</Form>
			{/if}
		</CardBody>
	</Card>
</Container>
