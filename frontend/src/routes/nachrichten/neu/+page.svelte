<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { nachrichtenApi, type EmpfaengerOption } from '$lib/api/nachrichten';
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

	// Admin (is_staff) hat auch change_liga via __all__ — daher (is_staff || hasPermission(...))
	// wäre hier verkehrt: Admin soll die Broadcast-Option NICHT automatisch bekommen, nur echte
	// Ligaleiter. Anders als beim Ausschluss-Muster aus CLAUDE.md geht es hier um einen
	// Einschluss — is_staff bewusst nicht mit einbezogen.
	const canBroadcast = $derived(!!auth.hasPermission('wettkampf.change_liga'));

	$effect(() => {
		if (auth.initialized && !auth.isAuthenticated) goto('/login');
	});

	let loading = $state(true);
	let empfaengerOptionen = $state<EmpfaengerOption[]>([]);
	let veranstaltungen = $state<Veranstaltung[]>([]);

	let modus = $state<'einzel' | 'broadcast'>('einzel');
	let empfaengerId = $state<number | 'admins' | ''>('');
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
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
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

	const canSend = $derived(
		!!betreff.trim() &&
			!!text.trim() &&
			(modus === 'einzel' ? empfaengerId !== '' : veranstaltungId !== '')
	);

	async function senden(e: Event) {
		e.preventDefault();
		if (!canSend) return;
		sending = true;
		fehler = '';
		try {
			if (modus === 'broadcast') {
				const result = await nachrichtenApi.broadcast(auth.accessToken!, {
					veranstaltung_id: veranstaltungId as number,
					betreff,
					text
				});
				toasts.success(
					$_('nachrichten.broadcast_gesendet_toast', { values: { anzahl: result.anzahl } })
				);
			} else {
				await nachrichtenApi.create(auth.accessToken!, {
					empfaenger_id: empfaengerId as number | 'admins',
					betreff,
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
		items={[{ label: $_('nachrichten.title'), href: '/nachrichten' }, { label: $_('nachrichten.neu') }]}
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
									<option value={o.id}>{o.username}</option>
								{/each}
								<option value="admins">{$_('nachrichten.an_admins')}</option>
							</select>
						</FormGroup>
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
									<option value={v.id}>{v.name} ({v.liga_name})</option>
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
