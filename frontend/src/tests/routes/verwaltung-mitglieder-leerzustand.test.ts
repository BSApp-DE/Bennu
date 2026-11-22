import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Page from '../../routes/verwaltung/mitglieder/+page.svelte';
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
	vereineApi: { listMitglieder: vi.fn(), deleteMitglied: vi.fn() }
}));

import { vereineApi } from '$lib/api/vereinsverwaltung';

const listMock = vereineApi.listMitglieder as ReturnType<typeof vi.fn>;

describe('Mitglieder-Liste — Leerzustand (Issue #129)', () => {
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
		expect(await screen.findByText(/Lege zuerst ein Mitglied an\./)).toBeInTheDocument();
		expect(document.getElementById('empty-mitglieder-new')).not.toBeNull();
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
		expect(
			await screen.findByText(/Es sind noch keine Vereinsmitglieder vorhanden\./)
		).toBeInTheDocument();
		expect(screen.queryByText(/Lege zuerst/)).toBeNull();
		expect(document.getElementById('empty-mitglieder-new')).toBeNull();
	});

	it('nur anonymisierte Mitglieder vorhanden: kein Leerzustand, DataTable bleibt', async () => {
		listMock.mockResolvedValue([
			{
				id: 1,
				first_name: 'Anonym',
				last_name: '[DSGVO-gelöscht]',
				birth_year: 1900,
				nationality: 'DE',
				member_number: 'DSGVO-1',
				club_id: 1,
				club_name: 'TV Test',
				joined_on: null,
				bio: '',
				photo_url: null,
				user_id: null,
				gdpr_deleted_at: '2026-10-05T10:00:00Z',
				fully_anonymized_at: null
			}
		]);
		render(Page);
		await waitFor(() => expect(screen.getByText('Keine Einträge vorhanden.')).toBeInTheDocument());
		expect(screen.queryByText(/Es sind noch keine Vereinsmitglieder vorhanden/)).toBeNull();
	});
});
