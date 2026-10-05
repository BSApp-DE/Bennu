import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import MitgliederPage from '../../routes/verwaltung/mitglieder/+page.svelte';
import { reactiveAuthMock } from '../mocks/authReactive.svelte';

// Tests für Issue #94: Der Filter „Anonymisierte anzeigen“ nutzt den Status `dsgvo_geloescht_am`
// (Backend: Issue #92) statt des Präfixes der Mitgliedsnummer.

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

function mitglied(id: number, vorname: string, extra: Record<string, unknown> = {}) {
	return {
		id,
		vorname,
		nachname: 'Test',
		geburtsjahr: 1980,
		nationalitaet: 'DE',
		mitgliedsnummer: `NR${id}`,
		verein_id: 1,
		verein_name: 'TV Test',
		beitrittsdatum: '2020-01-01',
		bio: '',
		foto_url: null,
		user_id: null,
		dsgvo_geloescht_am: null,
		vollstaendig_anonymisiert_am: null,
		...extra
	};
}

describe('Mitgliederliste — Anonymisierte anzeigen (Issue #94)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		reactiveAuthMock.initialized = true;
		reactiveAuthMock.accessToken = 'token';
		(vereineApi.listMitglieder as ReturnType<typeof vi.fn>).mockResolvedValue([
			mitglied(1, 'Normal'),
			mitglied(2, 'Schrittzwei', {
				mitgliedsnummer: 'DSGVO-2',
				dsgvo_geloescht_am: '2026-10-05T10:00:00Z'
			}),
			mitglied(3, 'Vollstaendig', {
				vorname: 'Anonym',
				nachname: '[DSGVO-gelöscht]',
				mitgliedsnummer: 'DSGVO-3',
				dsgvo_geloescht_am: '2026-10-05T10:00:00Z',
				vollstaendig_anonymisiert_am: '2026-10-05T11:00:00Z'
			}),
			// Präfix allein reicht nicht mehr: ohne Status bleibt das Mitglied sichtbar
			mitglied(4, 'NurPraefix', { mitgliedsnummer: 'DSGVO-4' })
		]);
	});

	async function renderListe() {
		render(MitgliederPage);
		await screen.findByText('Normal');
	}

	it('blendet DSGVO-gelöschte Mitglieder standardmäßig aus', async () => {
		await renderListe();
		expect(screen.getByText('Normal')).toBeInTheDocument();
		expect(screen.queryByText('Schrittzwei')).toBeNull();
		expect(screen.queryByText('[DSGVO-gelöscht]')).toBeNull();
	});

	it('erkennt den Status über dsgvo_geloescht_am, nicht über das Präfix der Mitgliedsnummer', async () => {
		await renderListe();
		expect(screen.getByText('NurPraefix')).toBeInTheDocument();
	});

	it('Checkbox #show-anonymisierte blendet sie ein und wieder aus', async () => {
		await renderListe();
		const schalter = document.getElementById('show-anonymisierte') as HTMLInputElement;
		await fireEvent.click(schalter);
		await waitFor(() => expect(screen.getByText('Schrittzwei')).toBeInTheDocument());
		expect(screen.getByText('[DSGVO-gelöscht]')).toBeInTheDocument();
		await fireEvent.click(schalter);
		await waitFor(() => expect(screen.queryByText('Schrittzwei')).toBeNull());
	});
});
