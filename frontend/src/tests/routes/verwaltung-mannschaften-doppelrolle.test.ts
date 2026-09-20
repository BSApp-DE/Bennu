import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import VerwaltungPage from '../../routes/verwaltung/+page.svelte';
import MannschaftenUebersichtPage from '../../routes/verwaltung/mannschaften/+page.svelte';

// Tests für Issue #61: Menüpunkt "Mannschaften" verschwand bei Doppelrolle
// Sportleiter+Ausrichter, weil die Sichtbarkeits-Bedingung jeden mit der Gruppe
// "Ausrichter" ausschloss — unabhängig von einer zusätzlichen Sportleiter-Rolle.

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'tok',
	user: {
		id: 1,
		is_staff: false,
		username: 'u',
		email: 'u@b.de',
		groups: [] as string[],
		permissions: [] as string[]
	},
	hasPermission: vi.fn((_p: string) => false),
	hasGroup: vi.fn((_g: string) => false)
}));
vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));

vi.mock('$lib/stores/einstellungen.svelte', () => ({
	einstellungen: { aktuellesSportjahr: 2025, loaded: true, load: vi.fn() }
}));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
const gotoMock = vi.hoisted(() => vi.fn());
vi.mock('$app/navigation', () => ({ goto: gotoMock }));
vi.mock('$lib/api/wettkampf', () => ({
	wettkampfApi: {
		listVeranstaltungen: vi.fn().mockResolvedValue([]),
		listMannschaften: vi.fn().mockResolvedValue([]),
		listDisziplinen: vi.fn().mockResolvedValue([]),
		createMannschaft: vi.fn(),
		deleteMannschaft: vi.fn()
	}
}));
vi.mock('$lib/api/vereinsverwaltung', () => ({
	vereineApi: { listVereine: vi.fn().mockResolvedValue([]) }
}));

// Sportleiter + Ausrichter gleichzeitig: manage_own_verein (Sportleiter) UND
// view_mannschaft (Ausrichter) vorhanden, plus Gruppe "Ausrichter".
function setDoppelrolle() {
	mockAuth.user = {
		id: 1,
		is_staff: false,
		username: 'sl-ausrichter',
		email: 'x@b.de',
		groups: ['Ausrichter'],
		permissions: ['vereinsverwaltung.manage_own_verein', 'wettkampf.view_mannschaft']
	};
	mockAuth.hasPermission.mockImplementation(
		(p: string) => p === 'vereinsverwaltung.manage_own_verein' || p === 'wettkampf.view_mannschaft'
	);
	mockAuth.hasGroup.mockImplementation((g: string) => g === 'Ausrichter');
}

// Ausschließlich Ausrichter: nur view_mannschaft, keine Sportleiter-/Ligaleiter-Permission.
function setNurAusrichter() {
	mockAuth.user = {
		id: 1,
		is_staff: false,
		username: 'nur-ausrichter',
		email: 'y@b.de',
		groups: ['Ausrichter'],
		permissions: ['wettkampf.view_mannschaft']
	};
	mockAuth.hasPermission.mockImplementation((p: string) => p === 'wettkampf.view_mannschaft');
	mockAuth.hasGroup.mockImplementation((g: string) => g === 'Ausrichter');
}

function setNurLigaleiter() {
	mockAuth.user = {
		id: 1,
		is_staff: false,
		username: 'll',
		email: 'z@b.de',
		groups: ['Ligaleiter'],
		permissions: ['wettkampf.change_liga']
	};
	mockAuth.hasPermission.mockImplementation((p: string) => p === 'wettkampf.change_liga');
	mockAuth.hasGroup.mockImplementation((g: string) => g === 'Ligaleiter');
}

describe('Menüpunkt Mannschaften — Doppelrolle Sportleiter+Ausrichter (Issue #61)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
	});

	it('Kachel auf /verwaltung ist für Sportleiter+Ausrichter-Doppelrolle sichtbar', () => {
		setDoppelrolle();
		render(VerwaltungPage);
		expect(screen.getByRole('link', { name: /mannschaften/i })).toBeInTheDocument();
	});

	it('Kachel auf /verwaltung bleibt für reinen Ausrichter unsichtbar (Regression zu #33)', () => {
		setNurAusrichter();
		render(VerwaltungPage);
		expect(screen.queryByRole('link', { name: /mannschaften/i })).not.toBeInTheDocument();
	});

	it('Kachel auf /verwaltung ist für reinen Ligaleiter sichtbar', () => {
		setNurLigaleiter();
		render(VerwaltungPage);
		expect(screen.getByRole('link', { name: /mannschaften/i })).toBeInTheDocument();
	});

	it('/verwaltung/mannschaften ist für Sportleiter+Ausrichter-Doppelrolle zugänglich (kein Redirect)', async () => {
		setDoppelrolle();
		render(MannschaftenUebersichtPage);
		await waitFor(() => expect(gotoMock).not.toHaveBeenCalledWith('/verwaltung'));
	});

	it('/verwaltung/mannschaften redirected reinen Ausrichter weiterhin weg (Regression zu #33)', async () => {
		setNurAusrichter();
		render(MannschaftenUebersichtPage);
		await waitFor(() => expect(gotoMock).toHaveBeenCalledWith('/verwaltung'));
	});
});
