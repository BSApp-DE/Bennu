<script lang="ts">
	import { _ } from 'svelte-i18n';
	import {
		Dropdown,
		DropdownToggle,
		DropdownMenu,
		DropdownItem,
		Icon
	} from '@sveltestrap/sveltestrap';
	import { auth } from '$lib/stores/auth.svelte';
	import { toasts } from '$lib/stores/toast.svelte';
	import type { RolleKey } from '$lib/api/auth';

	interface Props {
		onSwitch?: () => void;
	}
	let { onSwitch }: Props = $props();

	// Issue #113 — Rollenwahl nur für eingeloggte User mit mindestens zwei Rollen.
	const rollen = $derived(auth.user?.rollen ?? []);
	const visible = $derived(auth.isAuthenticated && rollen.length >= 2 && auth.activeRole !== null);

	let switching = $state(false);

	async function select(rolle: RolleKey) {
		if (switching || rolle === auth.activeRole) return;
		switching = true;
		try {
			// Speichert serverseitig und lädt danach die ganze Seite neu.
			await auth.switchRole(rolle);
			onSwitch?.();
		} catch {
			toasts.error($_('rollen.switch_failed'));
			switching = false;
		}
	}
</script>

{#if visible}
	<li class="nav-item">
		<Dropdown>
			<DropdownToggle color="outline-secondary" size="sm" caret title={$_('rollen.title')}>
				<Icon name="person-badge" class="me-1" />{$_(`rollen.${auth.activeRole}`)}
			</DropdownToggle>
			<DropdownMenu end>
				{#each rollen as rolle (rolle)}
					<DropdownItem
						active={rolle === auth.activeRole}
						disabled={switching}
						onclick={() => select(rolle)}
					>
						<Icon name="check2" class="me-2 {rolle === auth.activeRole ? '' : 'invisible'}" />{$_(
							`rollen.${rolle}`
						)}
					</DropdownItem>
				{/each}
			</DropdownMenu>
		</Dropdown>
	</li>
{/if}
