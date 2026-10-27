import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Page from '../../routes/verwaltung/vereine/+page.svelte';
import { reactiveAuthMock } from '../mocks/authReactive.svelte';

// Issue #129: Leere Liste darf keinen Endlos-Ladezyklus auslösen und zeigt einen Hinweis.

vi.mock('$lib/stores/auth.svelte', async () => {
	const { reactiveAuthMock } = await import('../mocks/authReactive.svelte');
	return { auth: reactiveAuthMock };
});
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn(), warning: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$lib/api/vereinsverwaltung', () => ({
	vereineApi: { listVereine: vi.fn(), deleteVerein: vi.fn() }
}));

import { vereineApi } from '$lib/api/vereinsverwaltung';

const listMock = vereineApi.listVereine as ReturnType<typeof vi.fn>;

describe('Vereine-Liste — Leerzustand (Issue #129)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		reactiveAuthMock.initialized = true;
		reactiveAuthMock.accessToken = 'token';
		reactiveAuthMock.user!.is_staff = true;
		reactiveAuthMock.hasPermission.mockImplementation(() => true);
		listMock.mockResolvedValue([]);
	});

	it('zeigt Hinweis und Anlegen-Button, Spinner verschwindet, genau ein Request', async () => {
		render(Page);
		expect(
			await screen.findByText(
				/Es sind noch keine Vereine vorhanden\. Lege zuerst einen Verein an\./
			)
		).toBeInTheDocument();
		expect(document.getElementById('empty-vereine-new')).not.toBeNull();
		expect(document.querySelector('.spinner-border')).toBeNull();
		await new Promise((r) => setTimeout(r, 50));
		expect(listMock).toHaveBeenCalledTimes(1);
	});

	it('ohne Anlege-Recht: Hinweis ohne Button und ohne „Lege zuerst“', async () => {
		reactiveAuthMock.user!.is_staff = false;
		reactiveAuthMock.hasPermission.mockImplementation(
			(...args: unknown[]) => !String(args[0]).startsWith('vereinsverwaltung.add_')
		);
		render(Page);
		expect(await screen.findByText(/Es sind noch keine Vereine vorhanden\./)).toBeInTheDocument();
		expect(screen.queryByText(/Lege zuerst/)).toBeNull();
		expect(document.getElementById('empty-vereine-new')).toBeNull();
	});
});
