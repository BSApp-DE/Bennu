import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import VeranstaltungFormPage from '../../routes/verwaltung/veranstaltungen/[id]/+page.svelte';

// Tests für Issue #82: Bestätigung vor Phasenwechsel (Admin darf auch zurück/springen).

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: {
		id: 1,
		is_staff: true,
		username: 'staff',
		email: 'staff@test.de',
		groups: [],
		permissions: []
	},
	hasPermission: vi.fn(() => true),
	hasGroup: vi.fn(() => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/'),
		params: { id: '10' },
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
		listLigen: vi.fn(),
		getVeranstaltung: vi.fn(),
		listWettkampftage: vi.fn(),
		getSpielplanTemplate: vi.fn(),
		listMannschaften: vi.fn(),
		createVeranstaltung: vi.fn(),
		updateVeranstaltung: vi.fn()
	}
}));
vi.mock('$lib/api/vereinsverwaltung', () => ({
	vereineApi: { listVereine: vi.fn() }
}));
vi.mock('$lib/api/druckvorlagen', () => ({
	druckvorlagenApi: { list: vi.fn() }
}));

import { wettkampfApi } from '$lib/api/wettkampf';
import { vereineApi } from '$lib/api/vereinsverwaltung';
import { druckvorlagenApi } from '$lib/api/druckvorlagen';
import { toastFromError } from '$lib/stores/toast.svelte';

function makeVeranstaltung(overrides: Partial<Record<string, unknown>> = {}) {
	return {
		id: 10,
		name: 'Testveranstaltung',
		sportjahr: 2026,
		liga_id: 1,
		liga_name: 'Testliga',
		ligaleiter: [
			{ id: 1, email: 'primaer@test.de' },
			{ id: 2, email: 'co@test.de' }
		],
		meldedeadline: '2026-06-01',
		groesse: 4,
		phase: 1,
		has_custom_spielplan: false,
		standard_vorlagen: [],
		...overrides
	};
}

function setStaff(isStaff: boolean) {
	mockAuth.user = { ...mockAuth.user, is_staff: isStaff };
}

describe('Veranstaltungs-Formular — Bestätigung vor Phasenwechsel (Issue #82)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		setStaff(false);
		(wettkampfApi.listLigen as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 1, name: 'Testliga' }
		]);
		(vereineApi.listVereine as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listWettkampftage as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.getSpielplanTemplate as ReturnType<typeof vi.fn>).mockResolvedValue(null);
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.updateVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue({});
	});

	async function renderMitPhase(phase: number) {
		(wettkampfApi.getVeranstaltung as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeVeranstaltung({ phase })
		);
		render(VeranstaltungFormPage);
		await waitFor(() => expect(wettkampfApi.getVeranstaltung).toHaveBeenCalled());
		await screen.findByText('Phase');
	}

	function phaseButton(n: 1 | 2 | 3) {
		return document.getElementById(`phase-btn-${n}`) as HTMLButtonElement | null;
	}

	function confirmButton() {
		return screen.getAllByRole('button', { name: /Phase wechseln/ }).pop()!;
	}

	it('Klick auf „Laufend" öffnet die Bestätigung ohne API-Call und nennt die Auswirkungen', async () => {
		await renderMitPhase(1);
		await fireEvent.click(phaseButton(2)!);
		const msg = await screen.findByText(/Du schaltest die Veranstaltung/);
		expect(msg.textContent).toContain('Testveranstaltung');
		expect(msg.textContent).toContain('„Laufend“');
		expect(msg.textContent).toContain('nicht mehr rückgängig');
		expect(wettkampfApi.updateVeranstaltung).not.toHaveBeenCalled();
	});

	it('Abbrechen schließt ohne API-Call', async () => {
		await renderMitPhase(1);
		await fireEvent.click(phaseButton(2)!);
		await screen.findByText(/Du schaltest die Veranstaltung/);
		await fireEvent.click(screen.getByRole('button', { name: /Abbrechen/ }));
		expect(wettkampfApi.updateVeranstaltung).not.toHaveBeenCalled();
		await waitFor(() =>
			expect(screen.queryByText(/Du schaltest die Veranstaltung/)).not.toBeInTheDocument()
		);
	});

	it('Bestätigen sendet die Phase und aktualisiert das Badge', async () => {
		await renderMitPhase(1);
		await fireEvent.click(phaseButton(2)!);
		await screen.findByText(/Du schaltest die Veranstaltung/);
		await fireEvent.click(confirmButton());
		await waitFor(() =>
			expect(wettkampfApi.updateVeranstaltung).toHaveBeenCalledWith('token', 10, { phase: 2 })
		);
		await waitFor(() => expect(phaseButton(3)!.disabled).toBe(false));
		expect(phaseButton(2)!.disabled).toBe(true);
	});

	it('Abgeschlossen: Text nennt Lesbarkeit und kein Zurück (Nicht-Admin)', async () => {
		await renderMitPhase(2);
		await fireEvent.click(phaseButton(3)!);
		const msg = await screen.findByText(/auf „Abgeschlossen“/);
		expect(msg.textContent).toContain('nur noch lesbar');
		expect(msg.textContent).toContain('nicht mehr rückgängig');
	});

	it('Ligaleiter sieht nur den nächsten Vorwärts-Button, keinen Geplant-Button', async () => {
		await renderMitPhase(2);
		expect(phaseButton(1)).toBeNull();
		expect(phaseButton(2)!.disabled).toBe(true);
		expect(phaseButton(3)!.disabled).toBe(false);
	});

	it('Admin sieht alle drei Buttons, nur die aktuelle Phase ist deaktiviert', async () => {
		setStaff(true);
		await renderMitPhase(2);
		expect(phaseButton(1)!.disabled).toBe(false);
		expect(phaseButton(2)!.disabled).toBe(true);
		expect(phaseButton(3)!.disabled).toBe(false);
	});

	it('Admin vorwärts: Hinweis auf spätere Rücksetzung statt „nicht rückgängig"', async () => {
		setStaff(true);
		await renderMitPhase(1);
		await fireEvent.click(phaseButton(2)!);
		const msg = await screen.findByText(/Du schaltest die Veranstaltung/);
		expect(msg.textContent).toContain('später wieder zurücksetzen');
		expect(msg.textContent).not.toContain('nicht mehr rückgängig');
	});

	it('Admin rückwärts: Warntext, Bestätigen sendet die kleinere Phase', async () => {
		setStaff(true);
		await renderMitPhase(2);
		await fireEvent.click(phaseButton(1)!);
		const msg = await screen.findByText(/Administrator-Aktion/);
		expect(msg.textContent).toContain('zurück auf „Geplant“');
		await fireEvent.click(confirmButton());
		await waitFor(() =>
			expect(wettkampfApi.updateVeranstaltung).toHaveBeenCalledWith('token', 10, { phase: 1 })
		);
	});

	it('Admin aus Abgeschlossen zurück auf Laufend', async () => {
		setStaff(true);
		await renderMitPhase(3);
		await fireEvent.click(phaseButton(2)!);
		const msg = await screen.findByText(/Administrator-Aktion/);
		expect(msg.textContent).toContain('zurück auf „Laufend“');
		await fireEvent.click(confirmButton());
		await waitFor(() =>
			expect(wettkampfApi.updateVeranstaltung).toHaveBeenCalledWith('token', 10, { phase: 2 })
		);
	});

	it('Admin-Sprung Geplant → Abgeschlossen zeigt den Sprung-Warntext', async () => {
		setStaff(true);
		await renderMitPhase(1);
		await fireEvent.click(phaseButton(3)!);
		const msg = await screen.findByText(/überspringst dabei die Phase/);
		expect(msg.textContent).toContain('Administrator-Aktion');
	});

	it('API-Fehler zeigt Toast, schließt die Bestätigung und lässt die Phase unverändert', async () => {
		const err = new Error('409');
		(wettkampfApi.updateVeranstaltung as ReturnType<typeof vi.fn>).mockRejectedValue(err);
		await renderMitPhase(1);
		await fireEvent.click(phaseButton(2)!);
		await screen.findByText(/Du schaltest die Veranstaltung/);
		await fireEvent.click(confirmButton());
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
		await waitFor(() =>
			expect(screen.queryByText(/Du schaltest die Veranstaltung/)).not.toBeInTheDocument()
		);
		expect(phaseButton(2)!.disabled).toBe(false);
		expect(phaseButton(3)!.disabled).toBe(true);
	});
});
