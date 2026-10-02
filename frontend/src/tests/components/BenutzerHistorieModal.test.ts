import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('$lib/stores/auth.svelte', async () => {
	const { reactiveAuthMock } = await import('../mocks/authReactive.svelte');
	return { auth: reactiveAuthMock };
});
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/admin', () => ({
	adminApi: { getBenutzerHistorie: vi.fn() }
}));

import BenutzerHistorieModal from '$lib/components/BenutzerHistorieModal.svelte';
import { adminApi, type BenutzerAenderung } from '$lib/api/admin';
import { toastFromError } from '$lib/stores/toast.svelte';

const getHistorie = adminApi.getBenutzerHistorie as ReturnType<typeof vi.fn>;

function eintrag(overrides: Partial<BenutzerAenderung> = {}): BenutzerAenderung {
	return {
		id: 1,
		zeitpunkt: '2026-10-02T10:30:00Z',
		benutzer_id: 7,
		benutzer_name: 'maxm',
		benutzer_geloescht: false,
		akteur_name: 'admin',
		aktion: 'verein_zugeordnet',
		verein_id: 5,
		verein_name: 'TV Test',
		rolle: 'Sportleiter',
		details: {},
		...overrides
	};
}

const USER = {
	id: 7,
	username: 'maxm',
	email: 'm@x.de',
	is_staff: false,
	is_active: true,
	groups: [],
	totp_active: false
};

describe('BenutzerHistorieModal (Issue #78)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		getHistorie.mockResolvedValue({ items: [eintrag()], total: 1 });
	});

	it('rendert Einträge mit Zeitpunkt, Akteur, Aktion, Verein und Rolle', async () => {
		render(BenutzerHistorieModal, { isOpen: true, toggle: vi.fn() });
		expect(await screen.findByText('TV Test')).toBeInTheDocument();
		expect(screen.getByText('02.10.26, 12:30')).toBeInTheDocument();
		expect(screen.getByText('admin')).toBeInTheDocument();
		expect(screen.getByText('Verein zugeordnet', { selector: 'td' })).toBeInTheDocument();
		expect(screen.getByText('Sportleiter')).toBeInTheDocument();
		expect(getHistorie).toHaveBeenCalledWith(
			'token',
			expect.objectContaining({ limit: 50, offset: 0 })
		);
	});

	it('zeigt Leerzustand', async () => {
		getHistorie.mockResolvedValue({ items: [], total: 0 });
		render(BenutzerHistorieModal, { isOpen: true, toggle: vi.fn() });
		expect(await screen.findByText('Keine Einträge gefunden.')).toBeInTheDocument();
	});

	it('zeigt Fehler per Toast', async () => {
		const err = new Error('boom');
		getHistorie.mockRejectedValue(err);
		render(BenutzerHistorieModal, { isOpen: true, toggle: vi.fn() });
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
	});

	it('filtert per Benutzer vor und blendet das Suchfeld aus', async () => {
		render(BenutzerHistorieModal, { isOpen: true, toggle: vi.fn(), benutzer: USER });
		await screen.findByText('TV Test');
		expect(getHistorie).toHaveBeenCalledWith('token', expect.objectContaining({ benutzer_id: 7 }));
		expect(screen.getByText('Historie: maxm')).toBeInTheDocument();
		expect(screen.queryByPlaceholderText(/Benutzername suchen/)).not.toBeInTheDocument();
	});

	it('kennzeichnet gelöschte Benutzer mit Badge', async () => {
		getHistorie.mockResolvedValue({
			items: [
				eintrag({ benutzer_id: null, benutzer_geloescht: true, aktion: 'benutzer_geloescht' })
			],
			total: 1
		});
		render(BenutzerHistorieModal, { isOpen: true, toggle: vi.fn() });
		expect(await screen.findByText('(gelöscht)')).toBeInTheDocument();
	});

	it('zeigt alt → neu bei Staff-Änderung', async () => {
		getHistorie.mockResolvedValue({
			items: [eintrag({ aktion: 'staff_geaendert', details: { alt: false, neu: true } })],
			total: 1
		});
		render(BenutzerHistorieModal, { isOpen: true, toggle: vi.fn() });
		expect(await screen.findByText('Administrator-Status geändert: nein → ja')).toBeInTheDocument();
	});

	it('Aktionsfilter ruft API mit aktion auf', async () => {
		render(BenutzerHistorieModal, { isOpen: true, toggle: vi.fn() });
		await screen.findByText('TV Test');
		await userEvent
			.setup()
			.selectOptions(screen.getByLabelText('Nach Aktion filtern'), 'rolle_entfernt');
		await waitFor(() =>
			expect(getHistorie).toHaveBeenLastCalledWith(
				'token',
				expect.objectContaining({ aktion: 'rolle_entfernt', offset: 0 })
			)
		);
	});

	it('Suche ruft API debounced mit suche auf', async () => {
		render(BenutzerHistorieModal, { isOpen: true, toggle: vi.fn() });
		await screen.findByText('TV Test');
		await userEvent.setup().type(screen.getByPlaceholderText(/Benutzername suchen/), 'max');
		await waitFor(
			() =>
				expect(getHistorie).toHaveBeenLastCalledWith(
					'token',
					expect.objectContaining({ suche: 'max' })
				),
			{ timeout: 2000 }
		);
	});

	it('„Mehr laden" hängt weitere Einträge an', async () => {
		getHistorie.mockResolvedValueOnce({ items: [eintrag({ id: 1 })], total: 2 });
		getHistorie.mockResolvedValueOnce({
			items: [eintrag({ id: 2, verein_name: 'SV Zwei' })],
			total: 2
		});
		render(BenutzerHistorieModal, { isOpen: true, toggle: vi.fn() });
		await screen.findByText('TV Test');
		await fireEvent.click(screen.getByRole('button', { name: /Mehr laden/ }));
		expect(await screen.findByText('SV Zwei')).toBeInTheDocument();
		expect(screen.getByText('TV Test')).toBeInTheDocument();
		expect(getHistorie).toHaveBeenLastCalledWith('token', expect.objectContaining({ offset: 1 }));
		expect(screen.queryByRole('button', { name: /Mehr laden/ })).not.toBeInTheDocument();
	});
});
