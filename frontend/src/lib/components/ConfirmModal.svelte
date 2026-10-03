<script lang="ts">
	import {
		Modal,
		ModalHeader,
		ModalBody,
		ModalFooter,
		Button,
		Spinner,
		Icon
	} from '@sveltestrap/sveltestrap';

	interface Props {
		open?: boolean;
		title?: string;
		message?: string;
		confirmLabel?: string;
		confirmColor?: string;
		confirmIcon?: string;
		/** Optionale zweite Aktion zwischen Abbrechen und Confirm (z.B. eine weniger
		 * destruktive Alternative). Wird nur gerendert, wenn onSecondary gesetzt ist. */
		secondaryLabel?: string;
		secondaryColor?: string;
		secondaryIcon?: string;
		onSecondary?: () => void;
		loading?: boolean;
		onConfirm: () => void;
		onCancel: () => void;
	}

	let {
		open = false,
		title = 'Bestätigen',
		message = '',
		confirmLabel = 'Löschen',
		confirmColor = 'danger',
		confirmIcon = 'trash',
		secondaryLabel = '',
		secondaryColor = 'primary',
		secondaryIcon = 'arrow-repeat',
		onSecondary,
		loading = false,
		onConfirm,
		onCancel
	}: Props = $props();

	// Issue #20 — Sveltestraps Modal.svelte setzt seine interne _isMounted-Flag im
	// outroend-Event der vorherigen Schließung unbedingt auf false, ohne zu prüfen ob
	// `isOpen` inzwischen (durch schnelles Wiederöffnen derselben Instanz) bereits wieder
	// true ist (identischer Root Cause wie Issue #18, dort für Anlegen/Bearbeiten-Modal-
	// Paare gefixt). ConfirmModal wird aber projektweit als EINE wiederverwendete Instanz
	// pro Seite eingesetzt (Ziel wechselt je Klick) — Löschen → Abbrechen → sofort erneut
	// Löschen reproduziert denselben Hang: Backdrop bleibt sichtbar, Dialog-Inhalt wird
	// leer/nicht-interaktiv. Da der Bug in der Bibliothek selbst liegt (kein Fix in
	// Sveltestrap 7.1.0 verfügbar) und ConfirmModal die einzige zentrale Stelle ist,
	// wird hier debounced statt an jeder Callsite: ein Wiederöffnen kurz nach dem
	// Schließen wartet den Rest eines 300ms-Sicherheitsfensters ab (Bootstraps Standard-
	// Fade-Transition ist ~150ms) - danach hat Sveltestraps outroend garantiert gefeuert
	// und die Instanz ist sauber zurückgesetzt, bevor sie erneut geöffnet wird.
	const REOPEN_GUARD_MS = 300;
	let internalOpen = $state(false);
	let closedAt = 0;

	$effect(() => {
		if (open) {
			if (!internalOpen) {
				const elapsed = Date.now() - closedAt;
				if (elapsed >= REOPEN_GUARD_MS) {
					internalOpen = true;
				} else {
					const timer = setTimeout(() => {
						internalOpen = true;
					}, REOPEN_GUARD_MS - elapsed);
					return () => clearTimeout(timer);
				}
			}
		} else if (internalOpen) {
			internalOpen = false;
			closedAt = Date.now();
		}
	});
</script>

<Modal isOpen={internalOpen} toggle={onCancel}>
	<ModalHeader toggle={onCancel}>{title}</ModalHeader>
	<ModalBody>
		<p class="mb-0">{message}</p>
	</ModalBody>
	<ModalFooter>
		<Button color="secondary" disabled={loading} onclick={onCancel}>
			<Icon name="x-lg" class="me-1" />Abbrechen
		</Button>
		{#if onSecondary}
			<Button color={secondaryColor} disabled={loading} onclick={onSecondary}>
				<Icon name={secondaryIcon} class="me-1" />{secondaryLabel}
			</Button>
		{/if}
		<Button color={confirmColor} disabled={loading} onclick={onConfirm}>
			{#if loading}<Spinner size="sm" class="me-1" />{/if}
			<Icon name={confirmIcon} class="me-1" />{confirmLabel}
		</Button>
	</ModalFooter>
</Modal>
