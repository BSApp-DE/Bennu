import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import DruckvorlagenPage from '../../routes/verwaltung/druckvorlagen/+page.svelte';
import { goto } from '$app/navigation';
import type { DruckVorlage } from '$lib/api/druckvorlagen';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { id: 1, is_staff: false, username: 'u', email: 'u@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn(() => true),
	hasGroup: vi.fn(() => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/druckvorlagen', () => ({
	druckvorlagenApi: {
		list: vi.fn(),
		delete: vi.fn(),
		duplizieren: vi.fn()
	}
}));

import { druckvorlagenApi } from '$lib/api/druckvorlagen';

const mockVorlagen: DruckVorlage[] = [
	{
		id: 1,
		name: 'Eigene Vorlage',
		dokument_typ: 'rueckennummern',
		sichtbarkeit: 'privat',
		owner_id: 1,
		template_json: {},
		ist_standard: false,
		erstellt_am: '2026-01-01T00:00:00Z',
		aktualisiert_am: '2026-01-01T00:00:00Z'
	},
	{
		id: 2,
		name: 'Standard Urkunde',
		dokument_typ: 'urkunde',
		sichtbarkeit: 'oeffentlich',
		owner_id: 99,
		template_json: {},
		ist_standard: true,
		erstellt_am: '2026-01-01T00:00:00Z',
		aktualisiert_am: '2026-01-01T00:00:00Z'
	}
];

describe('Druckvorlagen Liste', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.user = {
			id: 1,
			is_staff: false,
			username: 'u',
			email: 'u@b.de',
			groups: [],
			permissions: []
		};
		mockAuth.hasPermission.mockReturnValue(true);
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue(mockVorlagen);
	});

	it('shows loading spinner initially', () => {
		render(DruckvorlagenPage);
		expect(screen.getByRole('status')).toBeInTheDocument();
	});

	it('lists vorlagen after loading', async () => {
		render(DruckvorlagenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText('Eigene Vorlage')).toBeInTheDocument();
		expect(screen.getByText('Standard Urkunde')).toBeInTheDocument();
	});

	it('shows edit/delete only for own non-standard vorlagen', async () => {
		render(DruckvorlagenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(document.getElementById('edit-druckvorlage-1')).toBeInTheDocument();
		expect(document.getElementById('delete-druckvorlage-1')).toBeInTheDocument();
		expect(document.getElementById('edit-druckvorlage-2')).not.toBeInTheDocument();
		expect(document.getElementById('delete-druckvorlage-2')).not.toBeInTheDocument();
	});

	it('duplizieren is available for any visible vorlage', async () => {
		render(DruckvorlagenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(document.getElementById('duplizieren-druckvorlage-1')).toBeInTheDocument();
		expect(document.getElementById('duplizieren-druckvorlage-2')).toBeInTheDocument();
	});

	it('redirects away when user lacks view permission', async () => {
		mockAuth.hasPermission.mockReturnValue(false);
		render(DruckvorlagenPage);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/'));
	});

	it('calls delete API and removes row on confirm', async () => {
		const user = userEvent.setup();
		(druckvorlagenApi.delete as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
		render(DruckvorlagenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		await user.click(document.getElementById('delete-druckvorlage-1')!);
		// Gescoped auf den Dialog: der auslösende Zeilen-Button trägt seit der title-Fallback-
		// Accessible-Name-Änderung (Tooltip → title, Issue #17) selbst ebenfalls den Namen
		// "Löschen" und bliebe sonst im DOM als zweiter Treffer bestehen.
		await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: /löschen/i }));
		await waitFor(() => expect(druckvorlagenApi.delete).toHaveBeenCalledWith('token', 1));
	});
});
