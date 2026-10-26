import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import RoleSwitch from '$lib/components/RoleSwitch.svelte';
import { auth } from '$lib/stores/auth.svelte';
import { toasts } from '$lib/stores/toast.svelte';
import type { User } from '$lib/api/auth';

// Issue #113 — Rollenwechsel in der Navbar.
const baseUser: User = {
	id: 1,
	username: 'u',
	email: 'u@x.de',
	groups: [],
	permissions: [],
	is_staff: false
};

function setup(
	rollen: User['rollen'],
	activeRole: typeof auth.activeRole,
	token: string | null = 'tok'
) {
	auth.accessToken = token;
	auth.user = { ...baseUser, rollen };
	auth.activeRole = activeRole;
}

// Die Menüeinträge stehen auch bei geschlossenem Dropdown im DOM (CSS fehlt in happy-dom) —
// Toggle und Einträge daher über ihre Bootstrap-Klassen ansprechen.
const toggle = () => document.querySelector('.dropdown-toggle') as HTMLElement;
const items = () => [...document.querySelectorAll<HTMLButtonElement>('.dropdown-item')];
const item = (label: string) => items().find((i) => i.textContent?.trim() === label)!;

describe('RoleSwitch', () => {
	beforeEach(() => {
		vi.restoreAllMocks();
		auth.accessToken = null;
		auth.user = null;
		auth.activeRole = null;
		toasts.list.forEach((t) => toasts.dismiss(t.id));
	});

	it('ist bei ausgeloggten Usern unsichtbar', () => {
		setup(['SPORTLEITER', 'AUSRICHTER'], 'SPORTLEITER', null);
		render(RoleSwitch);
		expect(document.querySelector('.dropdown-toggle')).toBeNull();
	});

	it('ist bei nur einer Rolle unsichtbar', () => {
		setup(['SPORTLEITER'], 'SPORTLEITER');
		render(RoleSwitch);
		expect(document.querySelector('.dropdown-toggle')).toBeNull();
	});

	it('ist ohne Rollen unsichtbar', () => {
		setup([], null);
		render(RoleSwitch);
		expect(document.querySelector('.dropdown-toggle')).toBeNull();
	});

	it('zeigt bei zwei Rollen die aktive Rolle im Toggle', () => {
		setup(['SPORTLEITER', 'AUSRICHTER'], 'AUSRICHTER');
		render(RoleSwitch);
		expect(toggle()).toHaveTextContent('Ausrichter');
	});

	it('listet alle Rollen und markiert die aktive', async () => {
		setup(['ADMIN', 'LIGALEITER', 'SPORTLEITER', 'AUSRICHTER'], 'LIGALEITER');
		render(RoleSwitch);
		await userEvent.click(toggle());
		const items = await screen.findAllByRole('button', { name: /.+/, hidden: true });
		const labels = items.map((i) => i.textContent?.trim());
		expect(labels).toEqual(
			expect.arrayContaining(['Admin', 'Ligaleiter', 'Sportleiter', 'Ausrichter'])
		);
		const aktiv = items.find((i) => i.classList.contains('active'));
		expect(aktiv?.textContent?.trim()).toBe('Ligaleiter');
	});

	it('ruft beim Klick auf eine andere Rolle switchRole auf', async () => {
		setup(['SPORTLEITER', 'AUSRICHTER'], 'SPORTLEITER');
		const spy = vi.spyOn(auth, 'switchRole').mockResolvedValue(undefined);
		render(RoleSwitch);
		await userEvent.click(toggle());
		await userEvent.click(item('Ausrichter'));
		expect(spy).toHaveBeenCalledWith('AUSRICHTER');
	});

	it('ruft bei Klick auf die bereits aktive Rolle nichts auf', async () => {
		setup(['SPORTLEITER', 'AUSRICHTER'], 'SPORTLEITER');
		const spy = vi.spyOn(auth, 'switchRole').mockResolvedValue(undefined);
		render(RoleSwitch);
		await userEvent.click(toggle());
		await userEvent.click(item('Sportleiter'));
		expect(spy).not.toHaveBeenCalled();
	});

	it('deaktiviert die Einträge, solange der Wechsel läuft', async () => {
		setup(['SPORTLEITER', 'AUSRICHTER'], 'SPORTLEITER');
		let fertig!: () => void;
		vi.spyOn(auth, 'switchRole').mockReturnValue(new Promise<void>((r) => (fertig = r)));
		render(RoleSwitch);
		await userEvent.click(toggle());
		await userEvent.click(item('Ausrichter'));
		await waitFor(() => expect(item('Ausrichter')).toHaveClass('disabled'));
		fertig();
	});

	it('zeigt bei einem Fehler einen Toast und gibt die Einträge wieder frei', async () => {
		setup(['SPORTLEITER', 'AUSRICHTER'], 'SPORTLEITER');
		const spy = vi.spyOn(auth, 'switchRole').mockRejectedValue(new Error('boom'));
		render(RoleSwitch);
		await userEvent.click(toggle());
		await userEvent.click(item('Ausrichter'));
		await waitFor(() => expect(toasts.list).toHaveLength(1));
		expect(toasts.list[0].message).toBe(
			'Die Rolle konnte nicht gewechselt werden. Bitte versuche es erneut.'
		);
		expect(toasts.list[0].type).toBe('danger');
		expect(item('Ausrichter')).not.toHaveClass('disabled');
		expect(spy).toHaveBeenCalledTimes(1);
	});
});
