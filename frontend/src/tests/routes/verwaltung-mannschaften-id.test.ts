import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import MannschaftDetailPage from '../../routes/verwaltung/mannschaften/[id]/+page.svelte';

// Issue #35 — Phase-abhängige Sichtbarkeit von Nachmeldung/Entfernen auf
// /verwaltung/mannschaften/[id]. Backend erlaubt Nachmeldung bereits während
// Laufend (nur Abgeschlossen blockt hart) — das Frontend darf das nicht
// pauschal über eine einzige isLocked-Grenze strenger sperren.

vi.mock('$lib/stores/auth.svelte', async () => {
	const { reactiveAuthMock } = await import('../mocks/authReactive.svelte');
	return { auth: reactiveAuthMock };
});
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));

vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/'),
		params: { id: '1' },
		data: {},
		route: { id: null },
		status: 200,
		error: null,
		form: undefined,
		state: {}
	}),
	navigating: readable(null),
	updated: readable(false)
}));

vi.mock('$lib/api/wettkampf', () => ({
	wettkampfApi: {
		getMannschaft: vi.fn(),
		listMitglieder: vi.fn(),
		addMitglied: vi.fn(),
		removeMitglied: vi.fn(),
		updateMannschaft: vi.fn(),
		uploadFoto: vi.fn(),
		deleteFoto: vi.fn()
	}
}));
vi.mock('$lib/api/vereinsverwaltung', () => ({
	vereineApi: { listMitglieder: vi.fn() }
}));

import { wettkampfApi } from '$lib/api/wettkampf';
import { vereineApi } from '$lib/api/vereinsverwaltung';

function mannschaft(phase: number | null) {
	return {
		id: 1,
		verein_id: 1,
		verein_name: 'TV Test',
		sportjahr: 2025,
		nummer: 1,
		veranstaltung_id: phase === null ? null : 1,
		veranstaltung_name: phase === null ? null : 'Testveranstaltung',
		veranstaltung_phase: phase,
		liga_id: 1,
		liga_name: 'Testliga',
		mitglieder_count: 1,
		nummer_fixiert: false,
		nummer_doppelt: false,
		startposition: null,
		beschreibung: '',
		foto_url: null
	};
}

const MITGLIED = {
	id: 1,
	mannschaft_id: 1,
	vereinsmitglied_id: 1,
	vereinsmitglied_name: 'Max Mustermann',
	rueckennummer: 1
};

describe('Mannschaft-Detailseite — Phase-abhängige Nachmeldung/Entfernen (Issue #35)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(vereineApi.listMitglieder as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listMitglieder as ReturnType<typeof vi.fn>).mockResolvedValue([MITGLIED]);
	});

	it('Phase Geplant: Add-Formular und Entfernen-Button sichtbar, kein Alert', async () => {
		(wettkampfApi.getMannschaft as ReturnType<typeof vi.fn>).mockResolvedValue(mannschaft(1));
		render(MannschaftDetailPage);
		await waitFor(() => {
			expect(screen.getByTitle('Mitglied hinzufügen')).toBeInTheDocument();
		});
		expect(screen.getByTitle('Mitglied entfernen')).toBeInTheDocument();
		expect(screen.queryByText(/aufstellung ist gesperrt/i)).not.toBeInTheDocument();
	});

	it('Phase Laufend: Add-Formular bleibt sichtbar, Entfernen-Button verschwindet, Info-Hinweis', async () => {
		(wettkampfApi.getMannschaft as ReturnType<typeof vi.fn>).mockResolvedValue(mannschaft(2));
		render(MannschaftDetailPage);
		await waitFor(() => {
			expect(screen.getByTitle('Mitglied hinzufügen')).toBeInTheDocument();
		});
		expect(screen.queryByTitle('Mitglied entfernen')).not.toBeInTheDocument();
		expect(
			screen.getByText(/aufstellung ist gesperrt.*weiterhin.*nachmelden/is)
		).toBeInTheDocument();
		expect(
			screen.queryByText(/aufstellung ist gesperrt, da die veranstaltung/i)
		).not.toBeInTheDocument();
	});

	it('Phase Abgeschlossen: Add-Formular UND Entfernen-Button verschwinden, bestehender Warn-Hinweis', async () => {
		(wettkampfApi.getMannschaft as ReturnType<typeof vi.fn>).mockResolvedValue(mannschaft(3));
		render(MannschaftDetailPage);
		await waitFor(() => {
			expect(
				screen.getByText(/aufstellung ist gesperrt, da die veranstaltung/i)
			).toBeInTheDocument();
		});
		expect(screen.queryByTitle('Mitglied hinzufügen')).not.toBeInTheDocument();
		expect(screen.queryByTitle('Mitglied entfernen')).not.toBeInTheDocument();
	});
});
