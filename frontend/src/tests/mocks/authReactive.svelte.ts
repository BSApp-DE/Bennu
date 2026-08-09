import { vi } from 'vitest';

/**
 * Reaktiver Auth-Mock (mit echten $state-Feldern statt eines Plain-Objects) —
 * nötig um Issue #134 (ungewolltes Re-Triggern eines $effect durch einen
 * Hintergrund-Token-Refresh) in einem Component-Test überhaupt reproduzieren
 * zu können. Ein Plain-Mock-Objekt (wie in den übrigen Route-Tests) ist nicht
 * $state-proxied — eine Mutation daran löst in der getesteten Komponente gar
 * keine Reaktivität aus, unabhängig davon ob der Bug vorhanden ist oder nicht.
 */
class ReactiveAuthMock {
	initialized = $state(true);
	accessToken = $state('token');
	user = $state<{
		id: number;
		is_staff: boolean;
		username: string;
		email: string;
		groups: string[];
		permissions: string[];
	} | null>({
		id: 1,
		is_staff: true,
		username: 'staff',
		email: 'a@b.de',
		groups: [],
		permissions: []
	});
	hasPermission = vi.fn(() => true);
	hasGroup = vi.fn(() => false);
}

export const reactiveAuthMock = new ReactiveAuthMock();
